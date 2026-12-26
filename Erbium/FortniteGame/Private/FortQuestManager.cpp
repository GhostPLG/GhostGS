#include "pch.h"
#include "../Public/FortQuestManager.h"
#include "../Public/FortGameMode.h"
#include "../../Erbium/Public/GUI.h"
#include "../../Erbium/Public/Configuration.h"
#include <chrono>
#include <unordered_set>
#include <thread>

namespace
{
    std::string DescribeGameplayTags(const FGameplayTagContainer& Tags)
    {
        std::string Result;
        auto Append = [&Result](const TArray<FGameplayTag>& Values)
        {
            for (int32 Index = 0; Index < Values.Num(); Index++)
            {
                auto& Tag = Values.Get(Index, FGameplayTag::Size());
                if (!Result.empty())
                    Result += ",";
                Result += Tag.TagName.ToString();
            }
        };
        Append(Tags.GameplayTags);
        Append(Tags.ParentTags);
        return Result.empty() ? "none" : Result;
    }

    void ReportDailyQuestProgress(
        AFortPlayerControllerAthena* PlayerController,
        UFortQuestItemDefinition* QuestDefinition,
        FName BackendName,
        int32 Progress,
        bool Completed)
    {
        if (!PlayerController || !PlayerController->PlayerState || !QuestDefinition)
            return;

        auto QuestName = QuestDefinition->Name.ToString();
        if (QuestName.rfind("AthenaDaily", 0) != 0 &&
            QuestName.rfind("Athena_BattlePass_", 0) != 0)
            return;

        auto ObjectiveName = BackendName.ToString();
        if (QuestName.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_") != std::string::npos ||
            ObjectiveName.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_") != std::string::npos)
            return;

        auto AccountId = GetEpicAccountId(PlayerController->PlayerState);
        if (AccountId.empty())
            return;

        const auto Url = "http://127.0.0.1:3551/fortnite/api/internal/gs/profiles/" + AccountId + "/quest-progress";
        const auto TemplateId = "Quest:" + std::string(QuestName.begin(), QuestName.end());
        const auto Payload = "{\"templateId\":\"" + TemplateId + "\",\"objective\":\"" +
                             std::string(ObjectiveName.begin(), ObjectiveName.end()) + "\",\"progress\":" +
                             std::to_string(Progress) + ",\"completed\":" +
                             (Completed ? "true" : "false") + "}";
        const auto Objective = std::string(ObjectiveName.begin(), ObjectiveName.end());
        std::thread([Url, Payload, AccountId, TemplateId, Objective, Progress, Completed]()
        {
            auto Curl = curl_easy_init();
            if (!Curl)
            {
                Diagnostics::Log("[gs-backend] failed to initialize quest progress request");
                return;
            }
            auto Headers = curl_slist_append(nullptr, "Content-Type: application/json");
            curl_easy_setopt(Curl, CURLOPT_URL, Url.c_str());
            curl_easy_setopt(Curl, CURLOPT_POST, 1L);
            curl_easy_setopt(Curl, CURLOPT_POSTFIELDS, Payload.c_str());
            curl_easy_setopt(Curl, CURLOPT_HTTPHEADER, Headers);
            curl_easy_setopt(Curl, CURLOPT_CONNECTTIMEOUT_MS, 1000L);
            curl_easy_setopt(Curl, CURLOPT_TIMEOUT_MS, 3000L);

            const auto Result = curl_easy_perform(Curl);
            long HttpStatus = 0;
            curl_easy_getinfo(Curl, CURLINFO_RESPONSE_CODE, &HttpStatus);
            curl_slist_free_all(Headers);
            curl_easy_cleanup(Curl);

            if (Result != CURLE_OK || (HttpStatus != 204 && HttpStatus != 200))
                Diagnostics::Log("[gs-backend] failed to save quest | account=%s | quest=%s | objective=%s | http=%ld | error=%s",
                                 AccountId.c_str(), TemplateId.c_str(), Objective.c_str(), HttpStatus, curl_easy_strerror(Result));
            else
                Diagnostics::Log("[gs-backend] saved quest | account=%s | quest=%s | objective=%s | progress=%d | completed=%s",
                                 AccountId.c_str(), TemplateId.c_str(), Objective.c_str(), Progress, Completed ? "true" : "false");
        }).detach();
    }
}

struct FParseConditionResult
{
    bool bMatch;
    size_t NextStart;
};

static FParseConditionResult ParseCondition(UEAllocatedString Condition, const FGameplayTagContainer& TargetTags, const FGameplayTagContainer& SourceTags, const FGameplayTagContainer& ContextTags)
{
    size_t CondTypeStart = -1, CondTypeEnd = -1, NextCond = -1;

    for (auto& c : Condition)
    {
        if (CondTypeStart == -1)
        {
            bool ud = c == '>' || c == '<' || c == '=' || c == '&' || c == '|';
            if (!ud && strncmp((char*)&c, "HasTag", 6) == 0)
            {
                CondTypeStart = __int64(&c - Condition.data());
                CondTypeEnd = __int64(&c - Condition.data() + 6);
                continue;
            }
            else if (!ud && strncmp((char*)&c, "MissingTag", 10) == 0)
            {
                CondTypeStart = __int64(&c - Condition.data());
                CondTypeEnd = __int64(&c - Condition.data() + 10);
                continue;
            }
            else if (ud)
                CondTypeStart = __int64(&c - Condition.data());
        }
        else if (CondTypeStart != -1 && CondTypeEnd == -1 && (c != '>' && c != '<' && c != '=' && c != '&' && c != '|'))
            CondTypeEnd = __int64(&c - Condition.data());
        else if (CondTypeEnd != -1 && (c == '=' || c == '&' || c == '|'))
            NextCond = __int64(&c - Condition.data());

        if (CondTypeStart != -1 && CondTypeEnd != -1 && NextCond != -1)
            break;
    }

    if (CondTypeStart == Condition.npos)
    {
        CondTypeStart = Condition.find(" ");

        if (CondTypeStart == Condition.npos)
            return { false, NextCond };

        CondTypeStart++;

        if (CondTypeEnd == Condition.npos)
            CondTypeEnd = Condition.find(" ", CondTypeStart);

        NextCond = Condition.find("&&", CondTypeEnd + 1);
        if (NextCond == Condition.npos)
            NextCond = Condition.find("||", CondTypeEnd + 1);
    }
    else if (CondTypeEnd == Condition.npos)
        CondTypeEnd = CondTypeStart + 1;

    auto Left = Condition.substr(0, CondTypeStart - 1);
    auto CondType = Condition.substr(CondTypeStart, CondTypeEnd - CondTypeStart);
    auto Right = Condition.substr(CondTypeEnd + 1, NextCond == Condition.npos ? NextCond : (Condition.substr(NextCond - 1, 1) == " " ? NextCond - 1 : NextCond) - CondTypeEnd - 1);

    if (CondType == "HasTag" || CondType == "MissingTag")
    {
        FGameplayTagContainer Container;

        if (Left == "Target.Tags")
            Container = TargetTags;
        else if (Left == "Source.Tags")
            Container = SourceTags;
        else if (Left == "Context.Tags")
            Container = ContextTags;
        else
            return { false, NextCond };

        FGameplayTag Tag(FName(UEAllocatedWString(Right.begin(), Right.end()).c_str()));

        if (CondType == "HasTag")
            return { Container.HasTag(Tag), NextCond };
        else
            return { !Container.HasTag(Tag), NextCond };
    }
    else
    {
        printf("Condition: %s\n", Condition.c_str());
        printf("Hit unimplemented condition: %s, %s, %s\n", Left.c_str(), CondType.c_str(), Right.c_str());
    }

    return { false, NextCond };
}

static bool IsConditionMet(const FString& InCondition, const FGameplayTagContainer& TargetTags, const FGameplayTagContainer& SourceTags, const FGameplayTagContainer& ContextTags)
{
    if (InCondition.Num() <= 0)
        return true;

    auto Condition = InCondition.ToString();

    FParseConditionResult Result = ParseCondition(Condition, TargetTags, SourceTags, ContextTags);

    if (Result.NextStart != Condition.npos)
    {
    loop:
        if (Result.NextStart == Condition.npos)
            return Result.bMatch;
        auto Start = Condition.substr(Result.NextStart, 2);

        if (Start == "&&")
        {
            Condition = Condition.substr(Result.NextStart + 2);

            if (Condition.substr(0, 1) == " ")
                Condition = Condition.substr(1);

            auto LastResult = Result;

            Result = ParseCondition(Condition, TargetTags, SourceTags, ContextTags);

            if (!LastResult.bMatch || !Result.bMatch)
                Result.bMatch = false;

            goto loop;
        }
        else if (Start == "||")
        {
            Condition = Condition.substr(Result.NextStart + 2);

            if (Condition.substr(0, 1) == " ")
                Condition = Condition.substr(1);

            auto LastResult = Result;

            Result = ParseCondition(Condition, TargetTags, SourceTags, ContextTags);

            if (LastResult.bMatch || Result.bMatch)
                Result.bMatch = true;

            goto loop;
        }
        else
            return Result.bMatch;
    }

    return Result.bMatch;
}

void GiveAccolade(AFortPlayerControllerAthena* PlayerController, UFortAccoladeItemDefinition* Accolade, FPrimaryAssetId AssetId)
{
    printf("GiveAccolade %s\n", Accolade->Name.ToString().c_str());

    auto Info = (FXPEventInfo*)malloc(FXPEventInfo::Size());
    memset(Info, 0, FXPEventInfo::Size());

    Info->Accolade = AssetId;

    float XpValue = Accolade->XpRewardAmount.Evaluate();

    if (XpValue == 0)
        UDataTableFunctionLibrary::EvaluateCurveTableRow(Accolade->XpRewardAmount.Curve.CurveTable, FName(L"Default_Medal"), Accolade->XpRewardAmount.Value, nullptr, &XpValue, FString());

    Info->EventXpValue = (int32)XpValue;
    Info->RestedValuePortion = Info->EventXpValue;
    Info->RestedXPRemaining = Info->EventXpValue;
    Info->TotalXpEarnedInMatch = Info->EventXpValue + PlayerController->XPComponent->TotalXpEarned;
    Info->Priority = Accolade->Priority;
    Info->SimulatedText = Accolade->HasDescription() ? Accolade->Description : Accolade->ItemDescription;
    if (FXPEventInfo::HasSimulatedName())
        Info->SimulatedName = Accolade->HasDisplayName() ? Accolade->DisplayName : Accolade->ItemName;
    Info->EventName = Accolade->Name;
    Info->SeasonBoostValuePortion = 0;
    if (FXPEventInfo::HasPlayerController())
        Info->PlayerController = PlayerController;

    PlayerController->XPComponent->MatchXp += Info->EventXpValue;
    PlayerController->XPComponent->TotalXpEarned += Info->EventXpValue;

    PlayerController->XPComponent->OnXPEvent(*Info);
    free(Info);

    /*for (auto& SoftAccoladeToReplace : Accolade->AccoladeToReplace)
    {
        auto AccoladeToReplace = SoftAccoladeToReplace.Get();
        auto AthenaAccoladeIndex = PlayerController->XPComponent->PlayerAccolades.SearchIndex([&](FAthenaAccolades& item)
            { return item.AccoladeDef == AccoladeToReplace; });

        auto MedalIndex = PlayerController->XPComponent->MedalsEarned.SearchIndex([&](UFortAccoladeItemDefinition* item)
            { return item == AccoladeToReplace; });

        if (AthenaAccoladeIndex != -1)
            PlayerController->XPComponent->PlayerAccolades.Remove(AthenaAccoladeIndex);

        if (MedalIndex != -1)
            PlayerController->XPComponent->MedalsEarned.Remove(MedalIndex);
    }*/

    /*for (auto& AthenaAccolade : PlayerController->XPComponent->PlayerAccolades)
    {
        if (AthenaAccolade.AccoladeDef == Accolade)
        {
            AthenaAccolade.Count++;
            return;
        }
    }

    FAthenaAccolades AthenaAccolade{};
    AthenaAccolade.AccoladeDef = Accolade;
    AthenaAccolade.Count = 1;
    auto str = UEAllocatedWString(L"AthenaAccolade:") + Accolade->Name.ToWString();
    FString TemplateId;
    TemplateId.Reserve((int)str.size() + 1);
    for (auto& c : str)
    {
        TemplateId.Add(c);
    }
    AthenaAccolade.TemplateId = TemplateId;
    PlayerController->XPComponent->PlayerAccolades.Add(AthenaAccolade);*/

    if (Accolade->AccoladeType == 2)
    {
        PlayerController->XPComponent->MedalsEarned.Add(Accolade);
        PlayerController->XPComponent->ClientMedalsRecived(PlayerController->XPComponent->PlayerAccolades);
    }
}

std::unordered_map<UFortQuestManager*, std::unordered_set<UFortQuestItemDefinition*>> OncePerMatchMap;
std::unordered_map<UFortQuestManager*, std::unordered_map<UObject*, std::chrono::steady_clock::time_point>> RecentChestInteractions;
void ProgressQuest(UFortQuestManager* _this, AFortPlayerControllerAthena* PlayerController, UFortQuestItem* QuestItem, FName BackendName, int Count, UObject* TargetObject)
{
    auto QuestDefinition = QuestItem->ItemDefinition;
    auto QuestObjectivePtr = QuestItem->Objectives.Search([&](UFortQuestObjectiveInfo* Obj) { return Obj->BackendName == BackendName; });

    if (!QuestObjectivePtr)
        return; // if this somehow happens, we are just fucked

    if (QuestDefinition->HasbAthenaUpdateObjectiveOncePerMatch() && QuestDefinition->bAthenaUpdateObjectiveOncePerMatch)
    {
        auto& OncePerMatchSet = OncePerMatchMap[_this];
        if (OncePerMatchSet.contains(QuestDefinition))
            return;

        OncePerMatchSet.emplace(QuestDefinition);
    }

    auto QuestObjective = *QuestObjectivePtr;
    if (!QuestObjective || Count <= 0 || QuestObjective->RequiredCount <= 0)
        return;

    const auto ObjectiveName = BackendName.ToString();
    if ((ObjectiveName == "daily_athena_loot_chest_v2" ||
         ObjectiveName == "daily_battlepass_loot_chest") &&
        TargetObject)
    {
        const auto Now = std::chrono::steady_clock::now();
        auto& RecentTargets = RecentChestInteractions[_this];
        for (auto It = RecentTargets.begin(); It != RecentTargets.end();)
        {
            if (Now - It->second > std::chrono::seconds(5))
                It = RecentTargets.erase(It);
            else
                ++It;
        }

        const auto PreviousInteraction = RecentTargets.find(TargetObject);
        if (PreviousInteraction != RecentTargets.end() &&
            Now - PreviousInteraction->second <= std::chrono::milliseconds(1500))
        {
            PreviousInteraction->second = Now;
            Diagnostics::Log("[Quests] ignored duplicate chest interaction | objective=%s",
                             ObjectiveName.c_str());
            return;
        }
        RecentTargets[TargetObject] = Now;
    }

    const auto AchievedCount = QuestObjective->AchievedCount;
    if (AchievedCount >= QuestObjective->RequiredCount)
        return;

    const auto CandidateProgress = static_cast<int64_t>(AchievedCount) + Count;
    auto UpdatedProgress = CandidateProgress < QuestObjective->RequiredCount
                               ? static_cast<int32>(CandidateProgress)
                               : QuestObjective->RequiredCount;
    const auto ProgressDelta = UpdatedProgress - AchievedCount;
    if (ProgressDelta <= 0)
        return;

    QuestObjective->AchievedCount = UpdatedProgress;
    const bool bObjectiveCompleted = UpdatedProgress >= QuestObjective->RequiredCount;
    bool bAllObjectivesCompleted = true;
    for (auto& Objective : QuestItem->Objectives)
    {
        if (!Objective || Objective->AchievedCount < Objective->RequiredCount)
        {
            bAllObjectivesCompleted = false;
            break;
        }
    }

    Diagnostics::Log("[Quests] %s Progress: %d/%d | Completed: %s",
                     BackendName.ToString().c_str(), UpdatedProgress, QuestObjective->RequiredCount,
                     bObjectiveCompleted ? "true" : "false");
    // keep it the same damnit
    _this->SelfCompletedUpdatedQuest(PlayerController, QuestDefinition, BackendName, UpdatedProgress, ProgressDelta, nullptr, bObjectiveCompleted, bAllObjectivesCompleted);

    if (!UFortQuestManager::SelfCompletedUpdatedQuest__Ptr)
        _this->HandleQuestUpdated(PlayerController, QuestDefinition, BackendName, UpdatedProgress, ProgressDelta, nullptr, bObjectiveCompleted, bAllObjectivesCompleted);
    else if (!UFortQuestManager::HandleQuestUpdated__Ptr)
        _this->HandleQuestObjectiveUpdated(PlayerController, QuestDefinition, BackendName, UpdatedProgress, ProgressDelta, nullptr, bObjectiveCompleted, bAllObjectivesCompleted);
    else if (!UFortQuestManager::HandleQuestObjectiveUpdated__Ptr)
    {
        UFortQuestManagerComponent_Athena* QuestManagerComp = nullptr;

        for (auto& Component : _this->Components)
        {
            if (auto CastedComp = Component->Cast<UFortQuestManagerComponent_Athena>())
            {
                QuestManagerComp = CastedComp;
                break;
            }
        }

        if (QuestManagerComp)
            QuestManagerComp->HandleQuestObjectiveUpdated(PlayerController, QuestDefinition, BackendName, UpdatedProgress, ProgressDelta, nullptr, bObjectiveCompleted,
                                                          bAllObjectivesCompleted);
    }

    if (PlayerController->HasXPComponent())
    {
        PlayerController->XPComponent->QuestObjectiveUpdated(PlayerController, QuestDefinition, BackendName, ProgressDelta, bObjectiveCompleted, bAllObjectivesCompleted);
    }

    ReportDailyQuestProgress(PlayerController, QuestDefinition, BackendName, UpdatedProgress, bAllObjectivesCompleted);
}

std::unordered_map<AActor*, std::unordered_map<int32_t, int32_t>> CountThresholdMap;
std::unordered_set<UFortAccoladeItemDefinition*> OnlyOnceMap;

void UFortQuestManager::ProgressOutlivedObjectives(AActor* PlayerController, int32 PlayersOutlived)
{
    auto FortPC = PlayerController ? PlayerController->Cast<AFortPlayerControllerAthena>() : nullptr;
    if (!FortPC || PlayersOutlived <= 0)
        return;

    for (auto& Quest : CurrentQuests)
    {
        if (!Quest || Quest->HasCompletedQuest() || !Quest->ItemDefinition)
            continue;

        auto QuestDefinition = Quest->ItemDefinition;
        for (int Index = 0; Index < QuestDefinition->Objectives.Num(); Index++)
        {
            auto& Objective = QuestDefinition->Objectives.Get(Index, FFortMcpQuestObjectiveInfo::Size());
            const auto ObjectiveName = Objective.BackendName.ToString();
            if (ObjectiveName != "daily_athena_outlive_players_v3" &&
                ObjectiveName != "daily_athena_outlive_solo_players" &&
                ObjectiveName != "daily_athena_outlive_squad_players_v2" &&
                ObjectiveName != "athena_battlepass_outlive_players" &&
                ObjectiveName != "athena_battlepass_outlive_solo_players" &&
                ObjectiveName != "athena_battlepass_outlive_squad_players")
                continue;

            Diagnostics::Log("[Quests] outlived objective matched | objective=%s | delta=%d",
                             ObjectiveName.c_str(), PlayersOutlived);
            ProgressQuest(this, FortPC, Quest, Objective.BackendName, PlayersOutlived, nullptr);
        }
    }
}

void UFortQuestManager::ProgressPlacementObjectives(AActor* PlayerController, int32 Place, int32 MaxSquadSize)
{
    auto FortPC = PlayerController ? PlayerController->Cast<AFortPlayerControllerAthena>() : nullptr;
    if (!FortPC || Place < 1)
        return;

    Diagnostics::Log("[Quests] placement result | place=%d | maxSquadSize=%d | quests=%d",
                     Place, MaxSquadSize, CurrentQuests.Num());

    for (auto& Quest : CurrentQuests)
    {
        if (!Quest || Quest->HasCompletedQuest() || !Quest->ItemDefinition)
            continue;

        auto QuestDefinition = Quest->ItemDefinition;
        for (int Index = 0; Index < QuestDefinition->Objectives.Num(); Index++)
        {
            auto& Objective = QuestDefinition->Objectives.Get(Index, FFortMcpQuestObjectiveInfo::Size());
            const auto ObjectiveName = Objective.BackendName.ToString();
            Diagnostics::Log("[Quests] placement candidate | quest=%s | objective=%s",
                             QuestDefinition->Name.ToString().c_str(), ObjectiveName.c_str());

            if (ObjectiveName == "daily_athena_play_matches_v3" ||
                ObjectiveName == "daily_athena_play_matches" ||
                ObjectiveName == "athena_battlepass_play_matches")
            {
                Diagnostics::Log("[Quests] play matches objective matched | objective=%s", ObjectiveName.c_str());
                ProgressQuest(this, FortPC, Quest, Objective.BackendName, 1, nullptr);
                continue;
            }

            int32 RequiredPlacement = 0;
            if (MaxSquadSize == 1)
            {
                if ((ObjectiveName == "daily_athena_solo_top50" || ObjectiveName == "daily_athena_solo_top50_v2") ||
                    ObjectiveName == "athena_battlepass_solo_top50")
                    RequiredPlacement = 50;
                else if ((ObjectiveName == "daily_athena_solo_top25_v2" || ObjectiveName == "daily_athena_solo_top25") ||
                         ObjectiveName == "athena_battlepass_solo_top25")
                    RequiredPlacement = 25;
            }
            else if (MaxSquadSize == 4)
            {
                if ((ObjectiveName == "daily_athena_squad_top12" || ObjectiveName == "daily_athena_squad_top12_v2") ||
                    ObjectiveName == "athena_battlepass_squad_top12")
                    RequiredPlacement = 12;
                else if ((ObjectiveName == "daily_athena_squad_top6_v2" || ObjectiveName == "daily_athena_squad_top6") ||
                         ObjectiveName == "athena_battlepass_squad_top6")
                    RequiredPlacement = 6;
            }

            if (RequiredPlacement == 0 || Place > RequiredPlacement)
                continue;

            Diagnostics::Log("[Quests] placement objective matched | objective=%s | place=%d/%d",
                             ObjectiveName.c_str(), Place, RequiredPlacement);
            ProgressQuest(this, FortPC, Quest, Objective.BackendName, 1, nullptr);
        }
    }
}

void UFortQuestManager::SendStatEvent__Internal(AActor* PlayerController, long long StatEvent, int32 Count, UObject* TargetObject, FGameplayTagContainer TargetTags, FGameplayTagContainer SourceTags,
                                                FGameplayTagContainer ContextTags, bool* QuestActive, bool* QuestCompleted)
{
    if (!this)
        return;

    Diagnostics::Log("[QuestManager] dispatch stat event=%lld | count=%d | quests=%d",
                     StatEvent, Count, CurrentQuests.Num());

    static auto XPTable = FindObject<UDataTable>(L"/Game/Athena/Items/Quests/AthenaObjectiveStatXPTable.AthenaObjectiveStatXPTable");
    auto FortPC = (AFortPlayerControllerAthena*)PlayerController;

    if (XPTable && FortPC->HasXPComponent())
    {
        for (const auto& [Key, Value] : XPTable->RowMap)
        {
            auto Row = (FFortQuestObjectiveStatXPTableRow*)Value;

            if (Row->Type != (uint8_t)StatEvent) // todo: fix this count threshold stuff
                continue;

            if (!Row->HasAccoladePrimaryAssetId())
                break;

            auto Accolade = (UFortAccoladeItemDefinition*)UKismetSystemLibrary::GetObjectFromPrimaryAssetId(Row->AccoladePrimaryAssetId);

            if (!Accolade)
                continue;

            if (Row->bOnceOnly && OnlyOnceMap.contains(Accolade))
                continue;

            if (!TargetTags.HasAll(Row->TargetTags))
                continue;

            if (!SourceTags.HasAll(Row->SourceTags))
                continue;

            if (!ContextTags.HasAll(Row->ContextTags))
                continue;

            if (FFortQuestObjectiveStatXPTableRow::HasExcludeTargetTags() && TargetTags.HasAny(Row->ExcludeTargetTags))
                continue;

            if (FFortQuestObjectiveStatXPTableRow::HasExcludeSourceTags() && SourceTags.HasAny(Row->ExcludeSourceTags))
                continue;

            if (FFortQuestObjectiveStatXPTableRow::HasExcludeContextTags() && ContextTags.HasAny(Row->ExcludeContextTags))
                continue;

            if (!IsConditionMet(Row->Condition, TargetTags, SourceTags, ContextTags))
                continue;

            if (PlayerController)
            {
                auto& PrimaryAssetName = *(int32*)(__int64(&Row->AccoladePrimaryAssetId) + (VersionInfo.FortniteVersion >= 20 ? 4 : 8));
                if (PlayerController)
                    CountThresholdMap[PlayerController][PrimaryAssetName] += Count;

                if (Row->CountThreshhold > 0 && CountThresholdMap[PlayerController][PrimaryAssetName] != Row->CountThreshhold)
                    continue;

                auto AccoladeCount = 0;
                for (auto& AthenaAccolade : FortPC->XPComponent->PlayerAccolades)
                {
                    if (AthenaAccolade.AccoladeDef == Accolade)
                    {
                        AccoladeCount = AthenaAccolade.Count;
                        break;
                    }
                }

                printf("%s %d\n", Accolade->Name.ToString().c_str(), AccoladeCount);
                if (AccoladeCount > Row->MaxCount)
                    continue;

                if (Row->bOnceOnly)
                    OnlyOnceMap.emplace(Accolade);

                GiveAccolade(FortPC, Accolade, Row->AccoladePrimaryAssetId);
            }
        }
    }

    if (VersionInfo.FortniteVersion < 12 && StatEvent == EFortQuestObjectiveStatEvent::GetComplexCustom())
        return; // js crashes idk why

    for (auto& Quest : CurrentQuests)
    {
        if (Quest->HasCompletedQuest())
            continue;

        auto QuestDefinition = Quest->ItemDefinition;

        for (int i = 0; i < QuestDefinition->Objectives.Num(); i++)
        {
            auto& Objective = QuestDefinition->Objectives.Get(i, FFortMcpQuestObjectiveInfo::Size());

            if (Quest->HasCompletedObjectiveWithName(Objective.BackendName))
                continue;

            if (Objective.ObjectiveStatHandle.RowName.IsValid() && Objective.ObjectiveStatHandle.DataTable)
            {
                for (auto& [Key, Value] : Objective.ObjectiveStatHandle.DataTable->RowMap)
                {
                    if (Key != Objective.ObjectiveStatHandle.RowName)
                        continue;

                    auto Row = (FFortQuestObjectiveStatTableRow*)Value;

                    if (Row->Type != StatEvent)
                        continue;

                    // [quest-diag] avalia as 4 condicoes separadamente e loga
                    // o resultado booleano de cada uma, junto do objective e
                    // da linha do DataTable. Com bPermissiveQuestMatching=true
                    // as quatro sao ignoradas e a quest progride do mesmo jeito.
                    const bool bTargetOk = TargetTags.HasAll(Row->TargetTagContainer);
                    const bool bSourceOk = SourceTags.HasAll(Row->SourceTagContainer);
                    const bool bContextOk = VersionInfo.FortniteVersion >= 10 ? ContextTags.HasAll(Row->ContextTagContainer) : true;
                    const bool bConditionOk = IsConditionMet(Row->Condition, TargetTags, SourceTags, ContextTags);

                    Diagnostics::Log("[quest-diag] match quest=%s objective=%s row=%s target=%d source=%d context=%d condition=%d",
                                     QuestDefinition->Name.ToString().c_str(),
                                     Objective.BackendName.ToString().c_str(),
                                     Key.ToString().c_str(),
                                     (int)bTargetOk, (int)bSourceOk, (int)bContextOk, (int)bConditionOk);
                    if (!bSourceOk)
                        Diagnostics::Log("[quest-diag] source tags | objective=%s required=%s actual=%s",
                                         Objective.BackendName.ToString().c_str(),
                                         DescribeGameplayTags(Row->SourceTagContainer).c_str(),
                                         DescribeGameplayTags(SourceTags).c_str());

                    if (FConfiguration::bPermissiveQuestMatching || (bTargetOk && bSourceOk && bContextOk && bConditionOk))
                    {
                        Diagnostics::Log("[Quests] Update: %s", Objective.BackendName.ToString().c_str());
                        ProgressQuest(this, FortPC, Quest, Objective.BackendName, Count, TargetObject);
                    }
                }
            }
            else
            {
                if (FFortMcpQuestObjectiveInfo::HasInlineObjectiveStats())
                {
                    for (int i = 0; i < Objective.InlineObjectiveStats.Num(); i++)
                    {
                        auto& ObjectiveStat = Objective.InlineObjectiveStats.Get(i, FFortQuestObjectiveStat::Size());

                        if (ObjectiveStat.Type != StatEvent)
                            continue;

                        bool bFound = true;
                        for (int i = 0; i < ObjectiveStat.TagConditions.Num(); i++)
                        {
                            auto& Condition = ObjectiveStat.TagConditions.Get(i, FInlineObjectiveStatTagCheckEntry::Size());

                            auto& Tag = FInlineObjectiveStatTagCheckEntry::HasTag() ? Condition.Tag : Condition.tag;

                            bool bHasTag = false;
                            switch (Condition.Type)
                            {
                            case Target:
                                bHasTag = TargetTags.HasTag(Tag);
                                break;
                            case Source:
                                bHasTag = SourceTags.HasTag(Tag);
                                break;
                            case Context:
                                bHasTag = ContextTags.HasTag(Tag);
                                break;
                            }

                            if (Condition.Require ? !bHasTag : bHasTag)
                            {
                                bFound = false;
                                break;
                            }
                        }

                        if (!bFound)
                            continue;

                        if (!IsConditionMet(ObjectiveStat.Condition, TargetTags, SourceTags, ContextTags))
                            continue;

                        Diagnostics::Log("[Quests] Update inline objective: %s", Objective.BackendName.ToString().c_str());
                        ProgressQuest(this, FortPC, Quest, Objective.BackendName, Count, TargetObject);
                    }
                }
            }
        }
    }
}

bool bHasQueueStatEvent = false;

void UFortQuestManager::SendStatEvent(AActor* PlayerController, long long StatEvent, int32 Count, bool bAllowQueueStatEvent, UObject* TargetObject, FGameplayTagContainer TargetTags,
                                      FGameplayTagContainer AdditionalSourceTags, bool* QuestActive, bool* QuestCompleted)
{
    if ((bHasQueueStatEvent && !bAllowQueueStatEvent) || !this)
        return;

    FGameplayTagContainer PlayerSourceTags;
    FGameplayTagContainer ContextTags;

    GetSourceAndContextTags(&PlayerSourceTags, &ContextTags);

    Diagnostics::Log("[QuestManager] SendStatEvent (Event: %lld) | count=%d | quests=%d",
                     StatEvent, Count, CurrentQuests.Num());

    auto GameMode = (AFortGameModeAthena*)UWorld::GetWorld()->AuthorityGameMode;
    auto GameState = (AFortGameStateAthena*)GameMode->GameState;

    auto Playlist = VersionInfo.FortniteVersion >= 3.5 && GameMode->HasWarmupRequiredPlayerCount()
                        ? (GameMode->GameState->HasCurrentPlaylistInfo() ? GameMode->GameState->CurrentPlaylistInfo.BasePlaylist : GameMode->GameState->CurrentPlaylistData)
                        : nullptr;

    if (Playlist && Playlist->HasGameplayTagContainer())
        ContextTags.AppendTags(Playlist->GameplayTagContainer);

    FGameplayTagContainer SourceTags{};
    SourceTags.AppendTags(AdditionalSourceTags);
    SourceTags.AppendTags(PlayerSourceTags);

    SendStatEvent__Internal(PlayerController, StatEvent, Count, TargetObject, TargetTags, SourceTags, ContextTags, QuestActive, QuestCompleted);

    SourceTags.GameplayTags.Free();
    SourceTags.ParentTags.Free();
}

bool bHasQuestActive = false;
bool bHasQuestCompleted = false;
void SendComplexCustomStatEvent(UObject* Context, FFrame& Stack)
{
    UObject* TargetObject;
    FGameplayTagContainer AdditionalSourceTags;
    FGameplayTagContainer TargetTags;
    bool* QuestActive = nullptr;
    bool* QuestCompleted = nullptr;
    int32 Count;

    Stack.StepCompiledIn(&TargetObject);
    Stack.StepCompiledIn(&AdditionalSourceTags);
    Stack.StepCompiledIn(&TargetTags);
    if (bHasQuestActive)
        QuestActive = &Stack.StepCompiledInRef<bool>();
    if (bHasQuestCompleted)
        QuestCompleted = &Stack.StepCompiledInRef<bool>();
    Stack.StepCompiledIn(&Count);
    Stack.IncrementCode();
    auto QuestManager = (UFortQuestManager*)Context;

    auto PlayerController = (AFortPlayerControllerAthena*)QuestManager->GetPlayerControllerBP();

    Diagnostics::Log("[QuestManager] SendComplexCustomStatEvent");
    QuestManager->SendStatEvent(PlayerController, EFortQuestObjectiveStatEvent::GetComplexCustom(), Count, false, TargetObject, TargetTags, AdditionalSourceTags);
}

void QueueStatEvent(UFortQuestManager* QuestManager, uint8_t InType, UObject* InTargetObject, FGameplayTagContainer* InTargetTags, FGameplayTagContainer* InSourceTags, FGameplayTagContainer* InContextTags,
                    void* InObjectiveStat, FName InObjectiveBackendName, int InCount)
{
    Diagnostics::Log("[QuestManager] QueueStatEvent (Event: %d)", InType);

    auto GameMode = (AFortGameModeAthena*)UWorld::GetWorld()->AuthorityGameMode;
    auto GameState = (AFortGameStateAthena*)GameMode->GameState;

    auto Playlist = VersionInfo.FortniteVersion >= 3.5 && GameMode->HasWarmupRequiredPlayerCount()
                        ? (GameMode->GameState->HasCurrentPlaylistInfo() ? GameMode->GameState->CurrentPlaylistInfo.BasePlaylist : GameMode->GameState->CurrentPlaylistData)
                        : nullptr;

    if (Playlist && Playlist->HasGameplayTagContainer())
        (*InContextTags).AppendTags(Playlist->GameplayTagContainer);

    return QuestManager->SendStatEvent__Internal(QuestManager->GetPlayerControllerBP(), InType, InCount, InTargetObject, *InTargetTags, *InSourceTags, *InContextTags, nullptr, nullptr);
}

void UFortQuestManager::PostLoadHook()
{

    auto QueueStatEventAddr = FindQueueStatEvent();

    bHasQueueStatEvent = QueueStatEventAddr != 0;

    // [quest-diag] responde DE IMEDIATO no boot. Em 6.31 a string
    // "UFortQuestManager::QueueStatEvent..." NAO existe no binario (verificado
    // por busca), entao o esperado e address=0 e o unico feed de quests e o
    // SendStatEvent manual do Erbium (ex.: abertura de baus em
    // ServerAttemptInteract_).
    Diagnostics::Log("[quest-diag] FindQueueStatEvent=%p bHasQueueStatEvent=%d ver=%.2f",
                     (void*)QueueStatEventAddr, (int)bHasQueueStatEvent, VersionInfo.FortniteVersion);

    Diagnostics::Log("[QuestManager] queue stat event hook %s",
                     bHasQueueStatEvent ? "available" : "unavailable");
    Hooking::Hook(QueueStatEventAddr, QueueStatEvent);

    if (!bHasQueueStatEvent)
    {
        auto SendComplexCustomStatEventFn = GetDefaultObj()->GetFunction("SendComplexCustomStatEvent");

        if (SendComplexCustomStatEventFn)
            for (auto& Param : SendComplexCustomStatEventFn->GetParamsNamed().NameOffsetMap)
            {
                if (Param.Name == "QuestActive")
                    bHasQuestActive = true;
                else if (Param.Name == "QuestCompleted")
                    bHasQuestCompleted = true;
            }

        Hooking::ExecHook(SendComplexCustomStatEventFn, SendComplexCustomStatEvent);
    }
}
