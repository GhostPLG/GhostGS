=== Erbium/FortniteGame/Private/FortPlayerControllerAthena.cpp:1268 ===
1208: 
1209:             auto Interface = (IGameplayTagAssetInterface*)PlayerController->Pawn->GetInterface(IGameplayTagAssetInterface::StaticClass());
1210:             if (Interface)
1211:             {
1212:                 auto GetOwnedGameplayTags = (void (*)(IGameplayTagAssetInterface*, FGameplayTagContainer*))Interface->Vft[0x2];
1213:                 GetOwnedGameplayTags(Interface, &TargetTags);
1214:                 // Interface->GetOwnedGameplayTags(&TargetTags);
1215:             }
1216: 
1217:             FGameplayTagContainer WeaponSourceTags{};
1218:             if (KillerPawn && KillerPawn->CurrentWeapon)
1219:             {
1220:                 auto Weapon = (AFortWeapon*)KillerPawn->CurrentWeapon;
1221:                 auto WeaponData = Weapon ? Weapon->WeaponData : nullptr;
1222:                 if (WeaponData && WeaponData->HasGameplayTags())
1223:                     WeaponSourceTags.AppendTags(WeaponData->GameplayTags);
1224:             }
1225: 
1226:             KillerPlayerController->GetQuestManager(1)->SendStatEvent(
1227:                 KillerPlayerController,
1228:                 EFortQuestObjectiveStatEvent::GetKill(),
1229:                 1,
1230:                 false,
1231:                 PlayerController->Pawn,
1232:                 TargetTags,
1233:                 WeaponSourceTags);
1234: 
1235:             TargetTags.GameplayTags.Free();
1236:             TargetTags.ParentTags.Free();
1237:             WeaponSourceTags.GameplayTags.Free();
1238:             WeaponSourceTags.ParentTags.Free();
1239:         }
1240: 
1241:         static auto IsRespawningAllowedFunc = GameState->GetFunction("IsRespawningAllowed");
1242: 
1243:         bool bRespawnAllowed = false;
1244: 
1245:         if (!IsRespawningAllowedFunc)
1246:         {
1247:             auto Playlist = VersionInfo.FortniteVersion >= 3.5 && GameMode->HasWarmupRequiredPlayerCount()
1248:                                 ? (GameMode->GameState->HasCurrentPlaylistInfo() ? GameMode->GameState->CurrentPlaylistInfo.BasePlaylist : GameMode->GameState->CurrentPlaylistData)
1249:                                 : nullptr;
1250: 
1251:             // respawn except storm needs to be fixed
1252:             bRespawnAllowed = Playlist ? Playlist->RespawnType > 0 : false;
1253:         }
1254:         else
1255:             bRespawnAllowed = GameState->Call<bool>(IsRespawningAllowedFunc, PlayerState);
1256: 
1257:         if (!bRespawnAllowed && (PlayerController->Pawn ? !PlayerController->Pawn->IsDBNO() : true))
1258:         {
1259:             if (PlayerState->HasPlace())
1260:             {
1261:                 PlayerState->Place = GameState->PlayersLeft;
1262:                 PlayerState->OnRep_Place();
1263:             }
1264: 
1265:             const auto MaxSquadSize = ResolvePlaylistMaxSquadSize();
1266:             const auto Placement = PlayerState->HasPlace() ? PlayerState->Place : GameState->PlayersLeft;
1267:             if (auto QuestManager = PlayerController->GetQuestManager(1))
1268:                 QuestManager->ProgressPlacementObjectives(PlayerController, Placement, MaxSquadSize);
1269: 
1270:             int32 EligibleSurvivors = 0;
1271:             for (auto& AlivePlayer : GameMode->AlivePlayers)
1272:             {
1273:                 auto SurvivorController = AlivePlayer ? AlivePlayer->Cast<AFortPlayerControllerAthena>() : nullptr;
1274:                 if (!SurvivorController || SurvivorController == PlayerController || !SurvivorController->PlayerState)
1275:                     continue;
1276: 
1277:                 auto SurvivorState = (AFortPlayerStateAthena*)SurvivorController->PlayerState;
1278:                 if (MaxSquadSize > 1 && PlayerState->HasTeamIndex() && SurvivorState->HasTeamIndex() &&
1279:                     PlayerState->TeamIndex == SurvivorState->TeamIndex)
1280:                     continue;
1281: 
1282:                 auto QuestManager = SurvivorController->GetQuestManager(1);
1283:                 if (!QuestManager)
1284:                     continue;
1285: 
1286:                 QuestManager->ProgressOutlivedObjectives(SurvivorController, 1);
1287:                 EligibleSurvivors++;
1288:             }
1289:             Diagnostics::Log("[Quests] outlived opponents event | eligibleSurvivors=%d | maxSquadSize=%d",
1290:                              EligibleSurvivors, MaxSquadSize);
1291: 
1292:             AFortWeapon* DamageCauser = nullptr;
1293:             static auto ProjectileBaseClass = FindClass("FortProjectileBase");
1294:             if (DeathReport.DamageCauser ? DeathReport.DamageCauser->IsA(ProjectileBaseClass) : false)
1295:             {
1296:                 auto Owner = DeathReport.DamageCauser->Owner;
1297: 
1298:                 if (Owner->Cast<AFortWeapon>())
1299:                     DamageCauser = (AFortWeapon*)Owner;
1300:                 else if (auto Controller = Owner->Cast<AFortPlayerControllerAthena>())
1301:                     DamageCauser = (AFortWeapon*)Controller->Pawn->CurrentWeapon;
1302:                 else if (auto Pawn = Owner->Cast<AFortPlayerPawnAthena>())
1303:                     DamageCauser = (AFortWeapon*)Pawn->CurrentWeapon;
1304:             }
1305:             else if (auto Weapon = DeathReport.DamageCauser ? DeathReport.DamageCauser->Cast<AFortWeapon>() : nullptr)
1306:                 DamageCauser = Weapon;
1307:             if (RemoveFromAlivePlayers_)
1308:             {
1309:                 ((void (*)(AFortGameMode*, AFortPlayerControllerAthena*, AFortPlayerStateAthena*, AFortPlayerPawnAthena*, UFortItemDefinition*, uint8, char))RemoveFromAlivePlayers_)(
1310:                     GameMode, PlayerController, KillerPlayerState == PlayerState ? nullptr : KillerPlayerState, KillerPawn, DamageCauser->IsA<AFortWeapon>() ? DamageCauser->WeaponData : nullptr,
1311:                     PlayerState->HasDeathInfo() ? PlayerState->DeathInfo.DeathCause : 0, 0);
1312:             }
1313: 
1314:             if (VersionInfo.FortniteVersion >= 15)
1315:             {
1316:                 // static auto SpectatingName = FName(L"Spectating");
1317:                 // PlayerController->StateName = SpectatingName;

=== Erbium/FortniteGame/Private/FortPlayerControllerAthena.cpp:1286 ===
1226:             KillerPlayerController->GetQuestManager(1)->SendStatEvent(
1227:                 KillerPlayerController,
1228:                 EFortQuestObjectiveStatEvent::GetKill(),
1229:                 1,
1230:                 false,
1231:                 PlayerController->Pawn,
1232:                 TargetTags,
1233:                 WeaponSourceTags);
1234: 
1235:             TargetTags.GameplayTags.Free();
1236:             TargetTags.ParentTags.Free();
1237:             WeaponSourceTags.GameplayTags.Free();
1238:             WeaponSourceTags.ParentTags.Free();
1239:         }
1240: 
1241:         static auto IsRespawningAllowedFunc = GameState->GetFunction("IsRespawningAllowed");
1242: 
1243:         bool bRespawnAllowed = false;
1244: 
1245:         if (!IsRespawningAllowedFunc)
1246:         {
1247:             auto Playlist = VersionInfo.FortniteVersion >= 3.5 && GameMode->HasWarmupRequiredPlayerCount()
1248:                                 ? (GameMode->GameState->HasCurrentPlaylistInfo() ? GameMode->GameState->CurrentPlaylistInfo.BasePlaylist : GameMode->GameState->CurrentPlaylistData)
1249:                                 : nullptr;
1250: 
1251:             // respawn except storm needs to be fixed
1252:             bRespawnAllowed = Playlist ? Playlist->RespawnType > 0 : false;
1253:         }
1254:         else
1255:             bRespawnAllowed = GameState->Call<bool>(IsRespawningAllowedFunc, PlayerState);
1256: 
1257:         if (!bRespawnAllowed && (PlayerController->Pawn ? !PlayerController->Pawn->IsDBNO() : true))
1258:         {
1259:             if (PlayerState->HasPlace())
1260:             {
1261:                 PlayerState->Place = GameState->PlayersLeft;
1262:                 PlayerState->OnRep_Place();
1263:             }
1264: 
1265:             const auto MaxSquadSize = ResolvePlaylistMaxSquadSize();
1266:             const auto Placement = PlayerState->HasPlace() ? PlayerState->Place : GameState->PlayersLeft;
1267:             if (auto QuestManager = PlayerController->GetQuestManager(1))
1268:                 QuestManager->ProgressPlacementObjectives(PlayerController, Placement, MaxSquadSize);
1269: 
1270:             int32 EligibleSurvivors = 0;
1271:             for (auto& AlivePlayer : GameMode->AlivePlayers)
1272:             {
1273:                 auto SurvivorController = AlivePlayer ? AlivePlayer->Cast<AFortPlayerControllerAthena>() : nullptr;
1274:                 if (!SurvivorController || SurvivorController == PlayerController || !SurvivorController->PlayerState)
1275:                     continue;
1276: 
1277:                 auto SurvivorState = (AFortPlayerStateAthena*)SurvivorController->PlayerState;
1278:                 if (MaxSquadSize > 1 && PlayerState->HasTeamIndex() && SurvivorState->HasTeamIndex() &&
1279:                     PlayerState->TeamIndex == SurvivorState->TeamIndex)
1280:                     continue;
1281: 
1282:                 auto QuestManager = SurvivorController->GetQuestManager(1);
1283:                 if (!QuestManager)
1284:                     continue;
1285: 
1286:                 QuestManager->ProgressOutlivedObjectives(SurvivorController, 1);
1287:                 EligibleSurvivors++;
1288:             }
1289:             Diagnostics::Log("[Quests] outlived opponents event | eligibleSurvivors=%d | maxSquadSize=%d",
1290:                              EligibleSurvivors, MaxSquadSize);
1291: 
1292:             AFortWeapon* DamageCauser = nullptr;
1293:             static auto ProjectileBaseClass = FindClass("FortProjectileBase");
1294:             if (DeathReport.DamageCauser ? DeathReport.DamageCauser->IsA(ProjectileBaseClass) : false)
1295:             {
1296:                 auto Owner = DeathReport.DamageCauser->Owner;
1297: 
1298:                 if (Owner->Cast<AFortWeapon>())
1299:                     DamageCauser = (AFortWeapon*)Owner;
1300:                 else if (auto Controller = Owner->Cast<AFortPlayerControllerAthena>())
1301:                     DamageCauser = (AFortWeapon*)Controller->Pawn->CurrentWeapon;
1302:                 else if (auto Pawn = Owner->Cast<AFortPlayerPawnAthena>())
1303:                     DamageCauser = (AFortWeapon*)Pawn->CurrentWeapon;
1304:             }
1305:             else if (auto Weapon = DeathReport.DamageCauser ? DeathReport.DamageCauser->Cast<AFortWeapon>() : nullptr)
1306:                 DamageCauser = Weapon;
1307:             if (RemoveFromAlivePlayers_)
1308:             {
1309:                 ((void (*)(AFortGameMode*, AFortPlayerControllerAthena*, AFortPlayerStateAthena*, AFortPlayerPawnAthena*, UFortItemDefinition*, uint8, char))RemoveFromAlivePlayers_)(
1310:                     GameMode, PlayerController, KillerPlayerState == PlayerState ? nullptr : KillerPlayerState, KillerPawn, DamageCauser->IsA<AFortWeapon>() ? DamageCauser->WeaponData : nullptr,
1311:                     PlayerState->HasDeathInfo() ? PlayerState->DeathInfo.DeathCause : 0, 0);
1312:             }
1313: 
1314:             if (VersionInfo.FortniteVersion >= 15)
1315:             {
1316:                 // static auto SpectatingName = FName(L"Spectating");
1317:                 // PlayerController->StateName = SpectatingName;
1318:                 // PlayerController->ClientGotoState(SpectatingName);
1319:                 auto Pawn = PlayerController->Pawn;
1320:                 auto CharacterMovement = Pawn ? Pawn->CharacterMovement : nullptr;
1321:                 auto DisableMovement = CharacterMovement ? CharacterMovement->GetFunction("DisableMovement") : nullptr;
1322: 
1323:                 if (CharacterMovement && DisableMovement)
1324:                     CharacterMovement->ProcessEvent(DisableMovement, nullptr);
1325:             }
1326: 
1327:             if (PlayerController->Pawn && KillerPlayerState && KillerPlayerState != PlayerState &&
1328:                 KillerPlayerState->Place == 1 && KillerPlayerController)
1329:             {
1330:                 /*if (PlayerState->Place == 1)
1331:                 {
1332:                     KillerPlayerState = PlayerState;
1333:                     KillerPawn = (AFortPlayerPawnAthena*)PlayerController->Pawn;
1334:                 }*/
1335: 

=== Erbium/FortniteGame/Private/FortPlayerControllerAthena.cpp:1289 ===
1229:                 1,
1230:                 false,
1231:                 PlayerController->Pawn,
1232:                 TargetTags,
1233:                 WeaponSourceTags);
1234: 
1235:             TargetTags.GameplayTags.Free();
1236:             TargetTags.ParentTags.Free();
1237:             WeaponSourceTags.GameplayTags.Free();
1238:             WeaponSourceTags.ParentTags.Free();
1239:         }
1240: 
1241:         static auto IsRespawningAllowedFunc = GameState->GetFunction("IsRespawningAllowed");
1242: 
1243:         bool bRespawnAllowed = false;
1244: 
1245:         if (!IsRespawningAllowedFunc)
1246:         {
1247:             auto Playlist = VersionInfo.FortniteVersion >= 3.5 && GameMode->HasWarmupRequiredPlayerCount()
1248:                                 ? (GameMode->GameState->HasCurrentPlaylistInfo() ? GameMode->GameState->CurrentPlaylistInfo.BasePlaylist : GameMode->GameState->CurrentPlaylistData)
1249:                                 : nullptr;
1250: 
1251:             // respawn except storm needs to be fixed
1252:             bRespawnAllowed = Playlist ? Playlist->RespawnType > 0 : false;
1253:         }
1254:         else
1255:             bRespawnAllowed = GameState->Call<bool>(IsRespawningAllowedFunc, PlayerState);
1256: 
1257:         if (!bRespawnAllowed && (PlayerController->Pawn ? !PlayerController->Pawn->IsDBNO() : true))
1258:         {
1259:             if (PlayerState->HasPlace())
1260:             {
1261:                 PlayerState->Place = GameState->PlayersLeft;
1262:                 PlayerState->OnRep_Place();
1263:             }
1264: 
1265:             const auto MaxSquadSize = ResolvePlaylistMaxSquadSize();
1266:             const auto Placement = PlayerState->HasPlace() ? PlayerState->Place : GameState->PlayersLeft;
1267:             if (auto QuestManager = PlayerController->GetQuestManager(1))
1268:                 QuestManager->ProgressPlacementObjectives(PlayerController, Placement, MaxSquadSize);
1269: 
1270:             int32 EligibleSurvivors = 0;
1271:             for (auto& AlivePlayer : GameMode->AlivePlayers)
1272:             {
1273:                 auto SurvivorController = AlivePlayer ? AlivePlayer->Cast<AFortPlayerControllerAthena>() : nullptr;
1274:                 if (!SurvivorController || SurvivorController == PlayerController || !SurvivorController->PlayerState)
1275:                     continue;
1276: 
1277:                 auto SurvivorState = (AFortPlayerStateAthena*)SurvivorController->PlayerState;
1278:                 if (MaxSquadSize > 1 && PlayerState->HasTeamIndex() && SurvivorState->HasTeamIndex() &&
1279:                     PlayerState->TeamIndex == SurvivorState->TeamIndex)
1280:                     continue;
1281: 
1282:                 auto QuestManager = SurvivorController->GetQuestManager(1);
1283:                 if (!QuestManager)
1284:                     continue;
1285: 
1286:                 QuestManager->ProgressOutlivedObjectives(SurvivorController, 1);
1287:                 EligibleSurvivors++;
1288:             }
1289:             Diagnostics::Log("[Quests] outlived opponents event | eligibleSurvivors=%d | maxSquadSize=%d",
1290:                              EligibleSurvivors, MaxSquadSize);
1291: 
1292:             AFortWeapon* DamageCauser = nullptr;
1293:             static auto ProjectileBaseClass = FindClass("FortProjectileBase");
1294:             if (DeathReport.DamageCauser ? DeathReport.DamageCauser->IsA(ProjectileBaseClass) : false)
1295:             {
1296:                 auto Owner = DeathReport.DamageCauser->Owner;
1297: 
1298:                 if (Owner->Cast<AFortWeapon>())
1299:                     DamageCauser = (AFortWeapon*)Owner;
1300:                 else if (auto Controller = Owner->Cast<AFortPlayerControllerAthena>())
1301:                     DamageCauser = (AFortWeapon*)Controller->Pawn->CurrentWeapon;
1302:                 else if (auto Pawn = Owner->Cast<AFortPlayerPawnAthena>())
1303:                     DamageCauser = (AFortWeapon*)Pawn->CurrentWeapon;
1304:             }
1305:             else if (auto Weapon = DeathReport.DamageCauser ? DeathReport.DamageCauser->Cast<AFortWeapon>() : nullptr)
1306:                 DamageCauser = Weapon;
1307:             if (RemoveFromAlivePlayers_)
1308:             {
1309:                 ((void (*)(AFortGameMode*, AFortPlayerControllerAthena*, AFortPlayerStateAthena*, AFortPlayerPawnAthena*, UFortItemDefinition*, uint8, char))RemoveFromAlivePlayers_)(
1310:                     GameMode, PlayerController, KillerPlayerState == PlayerState ? nullptr : KillerPlayerState, KillerPawn, DamageCauser->IsA<AFortWeapon>() ? DamageCauser->WeaponData : nullptr,
1311:                     PlayerState->HasDeathInfo() ? PlayerState->DeathInfo.DeathCause : 0, 0);
1312:             }
1313: 
1314:             if (VersionInfo.FortniteVersion >= 15)
1315:             {
1316:                 // static auto SpectatingName = FName(L"Spectating");
1317:                 // PlayerController->StateName = SpectatingName;
1318:                 // PlayerController->ClientGotoState(SpectatingName);
1319:                 auto Pawn = PlayerController->Pawn;
1320:                 auto CharacterMovement = Pawn ? Pawn->CharacterMovement : nullptr;
1321:                 auto DisableMovement = CharacterMovement ? CharacterMovement->GetFunction("DisableMovement") : nullptr;
1322: 
1323:                 if (CharacterMovement && DisableMovement)
1324:                     CharacterMovement->ProcessEvent(DisableMovement, nullptr);
1325:             }
1326: 
1327:             if (PlayerController->Pawn && KillerPlayerState && KillerPlayerState != PlayerState &&
1328:                 KillerPlayerState->Place == 1 && KillerPlayerController)
1329:             {
1330:                 /*if (PlayerState->Place == 1)
1331:                 {
1332:                     KillerPlayerState = PlayerState;
1333:                     KillerPawn = (AFortPlayerPawnAthena*)PlayerController->Pawn;
1334:                 }*/
1335: 
1336:                 const auto MaxSquadSize = ResolvePlaylistMaxSquadSize();
1337:                 auto ReportPlacementWin = [MaxSquadSize](AFortPlayerControllerAthena* WinnerController)
1338:                 {

=== Erbium/FortniteGame/Private/FortPlayerControllerAthena.cpp:1346 ===
1286:                 QuestManager->ProgressOutlivedObjectives(SurvivorController, 1);
1287:                 EligibleSurvivors++;
1288:             }
1289:             Diagnostics::Log("[Quests] outlived opponents event | eligibleSurvivors=%d | maxSquadSize=%d",
1290:                              EligibleSurvivors, MaxSquadSize);
1291: 
1292:             AFortWeapon* DamageCauser = nullptr;
1293:             static auto ProjectileBaseClass = FindClass("FortProjectileBase");
1294:             if (DeathReport.DamageCauser ? DeathReport.DamageCauser->IsA(ProjectileBaseClass) : false)
1295:             {
1296:                 auto Owner = DeathReport.DamageCauser->Owner;
1297: 
1298:                 if (Owner->Cast<AFortWeapon>())
1299:                     DamageCauser = (AFortWeapon*)Owner;
1300:                 else if (auto Controller = Owner->Cast<AFortPlayerControllerAthena>())
1301:                     DamageCauser = (AFortWeapon*)Controller->Pawn->CurrentWeapon;
1302:                 else if (auto Pawn = Owner->Cast<AFortPlayerPawnAthena>())
1303:                     DamageCauser = (AFortWeapon*)Pawn->CurrentWeapon;
1304:             }
1305:             else if (auto Weapon = DeathReport.DamageCauser ? DeathReport.DamageCauser->Cast<AFortWeapon>() : nullptr)
1306:                 DamageCauser = Weapon;
1307:             if (RemoveFromAlivePlayers_)
1308:             {
1309:                 ((void (*)(AFortGameMode*, AFortPlayerControllerAthena*, AFortPlayerStateAthena*, AFortPlayerPawnAthena*, UFortItemDefinition*, uint8, char))RemoveFromAlivePlayers_)(
1310:                     GameMode, PlayerController, KillerPlayerState == PlayerState ? nullptr : KillerPlayerState, KillerPawn, DamageCauser->IsA<AFortWeapon>() ? DamageCauser->WeaponData : nullptr,
1311:                     PlayerState->HasDeathInfo() ? PlayerState->DeathInfo.DeathCause : 0, 0);
1312:             }
1313: 
1314:             if (VersionInfo.FortniteVersion >= 15)
1315:             {
1316:                 // static auto SpectatingName = FName(L"Spectating");
1317:                 // PlayerController->StateName = SpectatingName;
1318:                 // PlayerController->ClientGotoState(SpectatingName);
1319:                 auto Pawn = PlayerController->Pawn;
1320:                 auto CharacterMovement = Pawn ? Pawn->CharacterMovement : nullptr;
1321:                 auto DisableMovement = CharacterMovement ? CharacterMovement->GetFunction("DisableMovement") : nullptr;
1322: 
1323:                 if (CharacterMovement && DisableMovement)
1324:                     CharacterMovement->ProcessEvent(DisableMovement, nullptr);
1325:             }
1326: 
1327:             if (PlayerController->Pawn && KillerPlayerState && KillerPlayerState != PlayerState &&
1328:                 KillerPlayerState->Place == 1 && KillerPlayerController)
1329:             {
1330:                 /*if (PlayerState->Place == 1)
1331:                 {
1332:                     KillerPlayerState = PlayerState;
1333:                     KillerPawn = (AFortPlayerPawnAthena*)PlayerController->Pawn;
1334:                 }*/
1335: 
1336:                 const auto MaxSquadSize = ResolvePlaylistMaxSquadSize();
1337:                 auto ReportPlacementWin = [MaxSquadSize](AFortPlayerControllerAthena* WinnerController)
1338:                 {
1339:                     if (!WinnerController)
1340:                         return;
1341: 
1342:                     auto QuestManager = WinnerController->GetQuestManager(1);
1343:                     if (!QuestManager)
1344:                         return;
1345: 
1346:                     QuestManager->ProgressPlacementObjectives(WinnerController, 1, MaxSquadSize);
1347:                 };
1348:                 ReportPlacementWin(KillerPlayerController);
1349: 
1350:                 if (MaxSquadSize > 1)
1351:                 {
1352:                     for (auto& AlivePlayer : GameMode->AlivePlayers)
1353:                     {
1354:                         auto TeammateController = AlivePlayer ? AlivePlayer->Cast<AFortPlayerControllerAthena>() : nullptr;
1355:                         if (!TeammateController || TeammateController == KillerPlayerController || !TeammateController->PlayerState)
1356:                             continue;
1357: 
1358:                         auto TeammateState = (AFortPlayerStateAthena*)TeammateController->PlayerState;
1359:                         if (!TeammateState->HasTeamIndex() || TeammateState->TeamIndex != KillerPlayerState->TeamIndex)
1360:                             continue;
1361: 
1362:                         ReportPlacementWin(TeammateController);
1363:                     }
1364:                 }
1365: 
1366:                 auto KillerWeapon = DamageCauser ? DamageCauser->WeaponData : nullptr;
1367: 
1368:                 if (VersionInfo.FortniteVersion >= 16)
1369:                     KillerPlayerController->PlayWinEffects(KillerPawn, KillerWeapon, PlayerState->DeathInfo.DeathCause, false);
1370:                 KillerPlayerController->ClientNotifyWon(KillerPawn, KillerWeapon, PlayerState->DeathInfo.DeathCause);
1371:                 KillerPlayerController->ClientNotifyTeamWon(KillerPawn, KillerWeapon, PlayerState->DeathInfo.DeathCause);
1372: 
1373:                 if (KillerPlayerState != PlayerState && VersionInfo.FortniteVersion >= 19)
1374:                 {
1375:                     auto Crown = FindObject<UFortItemDefinition>(L"/VictoryCrownsGameplay/Items/AGID_VictoryCrown.AGID_VictoryCrown");
1376: 
1377:                     TArray<FFortItemEntryStateValue> StateValues{};
1378:                     auto Value = (FFortItemEntryStateValue*)malloc(FFortItemEntryStateValue::Size());
1379:                     memset((PBYTE)Value, 0, FFortItemEntryStateValue::Size());
1380: 
1381:                     Value->IntValue = 1;
1382:                     Value->StateType = 2;
1383:                     StateValues.Add(*Value, FFortItemEntryStateValue::Size());
1384: 
1385:                     free(Value);
1386:                     KillerPlayerController->WorldInventory->GiveItem(Crown, 1, 0, 0, true, true, 0, StateValues);
1387:                     StateValues.Free();
1388:                 }
1389: 
1390:                 GameState->WinningTeam = KillerPlayerState->TeamIndex;
1391:                 GameState->OnRep_WinningTeam();
1392:                 if (GameState->HasWinningPlayerState())
1393:                 {
1394:                     GameState->WinningPlayerState = KillerPlayerState;
1395:                     GameState->OnRep_WinningPlayerState();