// Per-frame update of every HUD part (NativeTick)
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "Core/RYUseKeys.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/CaveOddity.h" // G-52
#include "Activities/ClubStage.h"
#include "Activities/DormCanteen.h"
#include "Activities/DormFixture.h"
#include "Activities/GymStation.h"
#include "Escape/RocketChair.h"
#include "WorkStations/DailyCave.h" // G-43
#include "WorkStations/DailyLabyrinthMine.h" // G-42
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Smoking.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileStation.h"

void UWBP_MainHUDBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	TRACE_CPUPROFILER_EVENT_SCOPE(RY_HUDTick); // F7-10: the HUD's own per-frame work in Insights
	Super::NativeTick(MyGeometry, InDeltaTime);

	TickNotifications(InDeltaTime);
	TickFeedback(InDeltaTime);
	TickUpgrade(InDeltaTime);
	FitQuotaBar(MyGeometry.GetLocalSize().X);

	if (bIsInventoryOpen && bIsDraggingItem && bDragIsClickHoldMode && FSlateApplication::IsInitialized())
	{
		UpdateDragGhostPosition(FSlateApplication::Get().GetCursorPos());
	}

	if (AGS_IslandState* IslandState = CachedIslandState.Get())
	{
		if (Txt_PhaseTimer)
		{
			const int32 TotalSeconds = FMath::Max(0, FMath::FloorToInt(IslandState->GetPhaseTimeRemaining()));
			const int32 Minutes = TotalSeconds / 60;
			const int32 Seconds = TotalSeconds % 60;
			HudTexts.Set(Txt_PhaseTimer, FString::Printf(TEXT("%02d:%02d"), Minutes, Seconds));
		}

		if (Txt_DayNumber)
		{
			HudTexts.Set(Txt_DayNumber, FString::Printf(TEXT("GUN %d"), IslandState->CurrentDay));
		}
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		// The prompt card (or Held Flopping Fish double-slap prompt!)
		if (InteractCardRoot && Txt_InteractPrompt)
		{
			bool bShowPrompt = false;
			bool bShowMatRow = false;
			bool bForceBarOnly = false;
			float MatProgress = 0.f;
			FText RawPrompt;

			if (ACH_Prisoner* MyPrisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
			{
				if (ACaughtSeaActor* HeldFish = MyPrisoner->GetHeldFloppingFish())
				{
					const int32 DoneSlaps = 2 - HeldFish->GetSlapsRemaining();
					RawPrompt = FText::FromString(FString::Printf(TEXT("[E] BALIGI TOKATLA (%d/2)"), DoneSlaps));
					bShowPrompt = true;
					bForceBarOnly = true;
					MatProgress = static_cast<float>(DoneSlaps) / 2.f;
				}
			}

			// G-45: riding the mine cart or carrying its hopper
			if (!bShowPrompt)
			{
				RawPrompt = ABrakeCart::HandsPrompt(Cast<ACH_Prisoner>(PC->GetPawn()));
				bShowPrompt = !RawPrompt.IsEmpty();
			}

			// G-79: in the tuktuk
			if (!bShowPrompt)
			{
				RawPrompt = ATuktuk::HandsPrompt(Cast<ACH_Prisoner>(PC->GetPawn()));
				bShowPrompt = !RawPrompt.IsEmpty();
			}

			// G-52: an absurd find in the hands, its free other side, or the golden toilet below him
			if (!bShowPrompt)
			{
				const ACH_Prisoner* OddityPrisoner = Cast<ACH_Prisoner>(PC->GetPawn());
				RawPrompt = ACaveOddity::HandsPrompt(OddityPrisoner);
				bShowPrompt = !RawPrompt.IsEmpty();
				if (bShowPrompt)
				{
					MatProgress = OddityPrisoner->GetInteractionComponent()->GetOddityCharge();
					bForceBarOnly = MatProgress > 0.f;
				}
			}

			// G-53: a rocket chair in the hands or under him
			if (!bShowPrompt)
			{
				RawPrompt = ARocketChair::HandsPrompt(Cast<ACH_Prisoner>(PC->GetPawn()));
				bShowPrompt = !RawPrompt.IsEmpty();
			}

			// G-100: the club ship: money for the stage, drinks, seats
			if (!bShowPrompt && !bIsInventoryOpen)
			{
				RawPrompt = AClubStage::HandsPrompt(Cast<ACH_Prisoner>(PC->GetPawn()), MatProgress);
				bShowPrompt = !RawPrompt.IsEmpty();
				bForceBarOnly = bForceBarOnly || (bShowPrompt && MatProgress > 0.f);
			}

			// G-47: on a dorm bed or toilet
			if (!bShowPrompt)
			{
				if (const ADormFixture* FromSeat = ADormFixture::UsableFromSeat(Cast<ACH_Prisoner>(PC->GetPawn())))
				{
					RawPrompt = IInteractableInterface::Execute_GetInteractPrompt(FromSeat);
					bShowPrompt = !RawPrompt.IsEmpty();
				}
			}

			// G-124: on the bars or the bench of the dorm yard
			if (!bShowPrompt)
			{
				RawPrompt = AGymStation::HandsPrompt(Cast<ACH_Prisoner>(PC->GetPawn()));
				bShowPrompt = !RawPrompt.IsEmpty();
			}

			// G-18: while a station is worked by hand its mini-game panel says it all: no interact card over it
			const ACH_Prisoner* TactilePrisoner = Cast<ACH_Prisoner>(PC->GetPawn());
			const URYTactileComponent* LocalTactile = TactilePrisoner ? TactilePrisoner->GetTactileComponent() : nullptr;
			const bool bWorkingStation = LocalTactile && LocalTactile->GetActiveStation() != nullptr;
			const IRYTactileStation* Worked = bWorkingStation ? Cast<IRYTactileStation>(LocalTactile->GetActiveStation()) : nullptr;
			const auto Show = [](UWidget* Widget, bool bShown)
			{
				if (Widget && Widget->GetRenderOpacity() != (bShown ? 1.f : 0.f))
				{
					Widget->SetRenderOpacity(bShown ? 1.f : 0.f);
				}
			};
			// G-128: where the mouse moves a pointer over the work (UWBP_TactileHud) nothing is in the middle of the screen
			FVector Under;
			Show(CrosshairDot, !Worked || !Worked->TactilePointer(Under));
			// G-139: at a game table only the game counts
			const ERYStationScreen Screen = Worked ? Worked->TactileScreen() : ERYStationScreen::Whole;
			for (UWidget* Part : TableHidden)
			{
				Show(Part, Screen == ERYStationScreen::Whole);
			}
			Show(CashBox, Screen != ERYStationScreen::Nothing);

			if (!bShowPrompt && !bIsInventoryOpen && !bWorkingStation && !ATuktuk::RiddenBy(TactilePrisoner)) // G-79: what he sees through is his own seat
			{
				if (UWorld* World = GetWorld())
				{
					FVector CamLoc = FVector::ZeroVector;
					FVector TraceEnd = FVector::ZeroVector;
					if (const ACH_Prisoner* PrisonerPawn = Cast<ACH_Prisoner>(PC->GetPawn()))
					{
						PrisonerPawn->GetInteractionTrace(CamLoc, TraceEnd);
					}
					else
					{
						FRotator CamRot = FRotator::ZeroRotator;
						PC->GetPlayerViewPoint(CamLoc, CamRot);
						TraceEnd = CamLoc + (CamRot.Vector() * 250.f);
					}

					FHitResult Hit;
					FCollisionQueryParams Params(SCENE_QUERY_STAT(HUDInteractTrace), false);
					if (APawn* MyPawn = PC->GetPawn())
					{
						Params.AddIgnoredActor(MyPawn);
					}

					if (World->LineTraceSingleByChannel(Hit, CamLoc, TraceEnd, ECC_Visibility, Params))
					{
						if (AActor* HitActor = Hit.GetActor())
						{
							if (HitActor->GetClass()->ImplementsInterface(UInteractableInterface::StaticClass()))
							{
								const AVoxelMineGrid* MineGrid = Cast<AVoxelMineGrid>(HitActor);
								const AMineElevator* Elevator = Cast<AMineElevator>(HitActor);
								if (Elevator)
								{
									RawPrompt = Elevator->GetDynamicInteractPrompt(Hit.GetComponent());
									bShowPrompt = !RawPrompt.IsEmpty();
								}
								else if (const ATunnelMine* Tunnels = Cast<ATunnelMine>(HitActor)) // G-41
								{
									RawPrompt = Tunnels->GetDynamicInteractPrompt(Hit.GetComponent());
									bShowPrompt = !RawPrompt.IsEmpty();
								}
								else if (const ADailyCave* DailyCave = Cast<ADailyCave>(HitActor)) // G-43
								{
									RawPrompt = DailyCave->GetDynamicInteractPrompt(Hit.GetComponent());
									bShowPrompt = !RawPrompt.IsEmpty();
								}
								else if (const ADailyLabyrinthMine* LabMine = Cast<ADailyLabyrinthMine>(HitActor)) // G-42
								{
									RawPrompt = LabMine->GetDynamicInteractPrompt(Hit.GetComponent());
									bShowPrompt = !RawPrompt.IsEmpty();
								}
								else if (!MineGrid)
								{
									RawPrompt = IInteractableInterface::Execute_GetInteractPrompt(HitActor);
									bShowPrompt = !RawPrompt.IsEmpty();
								}
								else if (MineGrid->IsGhostSupportComponent(Hit.GetComponent()))
								{
									RawPrompt = FText::FromString(TEXT("ISKELET KUR"));
									bShowPrompt = true;

									int32 WoodDone = 0, MetalDone = 0, TallowDone = 0;
									if (MineGrid->GetClosestGhostCellProgress(CamLoc, WoodDone, MetalDone, TallowDone))
									{
										bShowMatRow = true;
										if (Txt_InteractWood)
										{
											HudTexts.Set(Txt_InteractWood, FString::Printf(TEXT("%d/8"), WoodDone));
											Txt_InteractWood->SetColorAndOpacity(FSlateColor(WoodDone >= 8 ? Col_CashGreen : Col_WarmCream));
										}
										if (Txt_InteractMetal)
										{
											HudTexts.Set(Txt_InteractMetal, FString::Printf(TEXT("%d/4"), MetalDone));
											Txt_InteractMetal->SetColorAndOpacity(FSlateColor(MetalDone >= 4 ? Col_CashGreen : Col_WarmCream));
										}
										if (Txt_InteractTallow)
										{
											HudTexts.Set(Txt_InteractTallow, FString::Printf(TEXT("%d/1"), TallowDone));
											Txt_InteractTallow->SetColorAndOpacity(FSlateColor(TallowDone >= 1 ? Col_CashGreen : Col_WarmCream));
										}
										MatProgress = static_cast<float>(WoodDone + MetalDone + TallowDone) / 13.f;
									}
								}
							}
						}
					}
				}
			}

			// G-115: something from the canteen in his hand
			if (!bShowPrompt && !bIsInventoryOpen && !bWorkingStation)
			{
				RawPrompt = ADormCanteen::HandsPrompt(TactilePrisoner);
				if (RawPrompt.IsEmpty() && TactilePrisoner)
				{
					RawPrompt = TactilePrisoner->GetSmokingComponent()->GetPrompt(); // G-126
				}
				bShowPrompt = !RawPrompt.IsEmpty();
			}

			// G-31: a ball in the hands or at the feet
			const UCOMP_PrisonerInteraction* Hands = TactilePrisoner ? TactilePrisoner->GetInteractionComponent() : nullptr;
			if (Hands && !bIsInventoryOpen && !bWorkingStation && (!bShowPrompt || Hands->GetBallCharge() > 0.f))
			{
				const FText BallPrompt = Hands->GetBallPrompt();
				if (!BallPrompt.IsEmpty())
				{
					RawPrompt = BallPrompt;
					bShowPrompt = true;
					bShowMatRow = false;
					MatProgress = Hands->GetBallCharge();
					bForceBarOnly = MatProgress > 0.f;
				}
			}
			// G-124: a weight in the hands, or the punch bag before him
			if (Hands && !bIsInventoryOpen && !bWorkingStation && (!bShowPrompt || Hands->GetGymCharge() > 0.f))
			{
				const FText GymPrompt = Hands->GetGymPrompt();
				if (!GymPrompt.IsEmpty())
				{
					RawPrompt = GymPrompt;
					bShowPrompt = true;
					bShowMatRow = false;
					MatProgress = Hands->GetGymCharge();
					bForceBarOnly = MatProgress > 0.f;
				}
			}
			// G-103: the drop key, behind what the other keys do; not while a throw is being charged
			if (Hands && !bIsInventoryOpen && !bWorkingStation && Hands->GetGymCharge() <= 0.f && Hands->GetBallCharge() <= 0.f && Hands->GetOddityCharge() <= 0.f)
			{
				const FString Drop = TactilePrisoner->GetCarryComponent()->GetDropHint(!bShowPrompt);
				if (!Drop.IsEmpty())
				{
					RawPrompt = FText::FromString(bShowPrompt ? RawPrompt.ToString().TrimStartAndEnd() + TEXT("   -   ") + Drop : Drop);
					bShowPrompt = true;
				}
			}
			if (bShowPrompt)
			{
				FString TitleStr = RawPrompt.ToString().TrimStartAndEnd();
				// G-94: the key cap shows the key the prompt names; one without a key ("Koltuklar Dolu") has no cap
				const FString Key = RYUseKeys::TakeKeyOff(TitleStr);
				if (Txt_InteractKeyLabel && InteractKeyBox)
				{
					HudTexts.Set(Txt_InteractKeyLabel, Key.ToUpper());
					InteractKeyBox->SetVisibility(Key.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
				}
				HudTexts.Set(Txt_InteractPrompt, TitleStr.ToUpper());
			}
			if (InteractMatRow)
			{
				InteractMatRow->SetVisibility(bShowMatRow ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
			}
			if (Bar_InteractProgress)
			{
				Bar_InteractProgress->SetPercent(MatProgress);
				Bar_InteractProgress->SetVisibility((bShowMatRow || bForceBarOnly) ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
			}
			// G-114: at a station and with the bag open its place belongs to their panel
			InteractCardRoot->SetVisibility(bShowPrompt && !bWorkingStation && !bIsInventoryOpen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
		}

		// Fishing Tension Dial while pulling a catch
		if (FishingGaugeRoot)
		{
			bool bShowFishing = false;
			if (ACH_Prisoner* MyPrisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
			{
				if (AFishingBobber* Bobber = MyPrisoner->GetActiveFishingBobber())
				{
					if (Bobber->BobberState == EFishingBobberState::Biting && !Bobber->IsReelingForDisplay() && !bIsInventoryOpen)
					{
						// F4-06: the bite only waits a moment
						bShowFishing = true;
						if (Txt_FishingGaugeHeader) { HudTexts.Set(Txt_FishingGaugeHeader, TEXT("ISIRDI! HEMEN [SOL TIK]!")); Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_CashGreen)); }
						if (Txt_FishZoneBadge) { HudTexts.Set(Txt_FishZoneBadge, TEXT("SIMDI!")); Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_CashGreen)); }
						if (Bar_FishingProgress) { Bar_FishingProgress->SetPercent(0.f); }
						if (Bar_FishingDanger)   { Bar_FishingDanger->SetPercent(0.f); }
					}
					else if (Bobber->IsReelingForDisplay() && !bIsInventoryOpen)
					{
						bShowFishing = true;
						const float Spd = FMath::Clamp(Bobber->ReelSpeed, 0.f, 1.f);
						const float Danger = FMath::Clamp(Bobber->EscapeDanger, 0.f, 1.f);

						if (FishDialMID)
						{
							FishDialMID->SetScalarParameterValue(TEXT("NeedleVal"), Spd);
							FishDialMID->SetScalarParameterValue(TEXT("DangerPct"), Danger);
							FishDialMID->SetScalarParameterValue(TEXT("BandLow"), Bobber->GetBandLow()); // G-92: a better rod has a wider green part
							FishDialMID->SetScalarParameterValue(TEXT("BandHigh"), Bobber->GetBandHigh());
						}
						if (Img_FishDialNeedle)
						{
							Img_FishDialNeedle->SetRenderTransformAngle((Spd - 0.5f) * 168.f);
						}
						if (Img_FishCatchBadge)
						{
							UTexture2D* CatchTex = Tex_IconFish;
							if (Bobber->RolledCatchType == ESeaCatchType::YellowBoot && Tex_IconYellowBoot)
							{
								CatchTex = Tex_IconYellowBoot;
							}
							else if (Bobber->RolledCatchType == ESeaCatchType::GoldNecklace && Tex_IconGoldNecklace)
							{
								CatchTex = Tex_IconGoldNecklace;
							}
							if (CatchTex)
							{
								FSlateBrush CB;
								CB.SetResourceObject(CatchTex);
								CB.ImageSize = FVector2D(34.f, 34.f);
								CB.DrawAs = ESlateBrushDrawType::Image;
								Img_FishCatchBadge->SetBrush(CB);
							}
						}
						if (Txt_FishingGaugeHeader && Txt_FishZoneBadge)
						{
							if (Spd < Bobber->GetBandLow())
							{
								HudTexts.Set(Txt_FishingGaugeHeader, TEXT("COK YAVAS! [SOL TIK] BAS!"));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_FadedRed));
								HudTexts.Set(Txt_FishZoneBadge, TEXT("YAVAS!"));
								Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_FadedRed));
							}
							else if (Spd > Bobber->GetBandHigh())
							{
								HudTexts.Set(Txt_FishingGaugeHeader, TEXT("COK HIZLI! [SOL TIK] BIRAK!"));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_FadedRed));
								HudTexts.Set(Txt_FishZoneBadge, TEXT("GERGIN!"));
								Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_FadedRed));
							}
							else
							{
								HudTexts.Set(Txt_FishingGaugeHeader, TEXT("ORTA HIZ • DENGEYI KORU!"));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_CashGreen));
								HudTexts.Set(Txt_FishZoneBadge, TEXT("DENGE"));
								Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_CashGreen));
							}
						}
						if (Bar_FishingProgress) { Bar_FishingProgress->SetPercent(Bobber->ReelProgress); }
						if (Bar_FishingDanger)   { Bar_FishingDanger->SetPercent(Danger); }
					}
				}
			}
			FishingGaugeRoot->SetVisibility(bShowFishing ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		}

		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			// 1. Update Dual-Ring Material (Left = Health/Oxygen, Right = Stamina)
			if (Bar_HudStamina)
			{
				Bar_HudStamina->SetPercent(Prisoner->GetStaminaPercent());
			}
			if (Txt_HudCash)
			{
				const int32 Pocket = Prisoner->GetStashComponent() ? Prisoner->GetStashComponent()->PersonalBlackMarketCoins : 0;
				const AGS_IslandState* GS = CachedIslandState.Get();
				const int32 Shared = GS ? GS->SharedVaultCoins : 0;
				HudTexts.Set(Txt_HudCash, FString::Printf(TEXT("CEP: $%d   |   KASA: $%d"), Pocket, Shared));
			}
			if (DualRingMID)
			{
				float LeftPct = 0.f; // only the air under water; there is no health in the game (G-44)
				if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
				{
					if (Stash->bIsUnderwater && Stash->MaxOxygen > 0.f)
					{
						LeftPct = FMath::Clamp(Stash->CurrentOxygen / Stash->MaxOxygen, 0.f, 1.f);
					}
				}
				const float StaminaPct = Prisoner->GetStaminaPercent();
				DualRingMID->SetScalarParameterValue(TEXT("HealthPct"), LeftPct);
				DualRingMID->SetScalarParameterValue(TEXT("StaminaPct"), StaminaPct);

				if (Txt_RingHealthPct)
				{
					const bool bOxy = Prisoner->GetStashComponent() && Prisoner->GetStashComponent()->bIsUnderwater;
					HudTexts.Set(Txt_RingHealthPct, bOxy ? FString::Printf(TEXT("OKSIJEN\n(%d%%)"), FMath::RoundToInt(LeftPct * 100.f)) : FString());
				}
				if (Txt_RingStaminaPct)
				{
					HudTexts.Set(Txt_RingStaminaPct, FString::Printf(
						TEXT("STAMINA\n(%d%%)"), FMath::RoundToInt(StaminaPct * 100.f)));
				}
			}

			if (Txt_RingCenterAlert)
			{
				if (Prisoner->IsTased())
				{
					HudTexts.Set(Txt_RingCenterAlert, TEXT("SOK!"));
					Txt_RingCenterAlert->SetColorAndOpacity(FSlateColor(Col_FadedRed));
				}
				else if (Prisoner->IsStaminaExhausted())
				{
					HudTexts.Set(Txt_RingCenterAlert, TEXT("YORGUN"));
					Txt_RingCenterAlert->SetColorAndOpacity(FSlateColor(Col_MustardGold));
				}
				else
				{
					HudTexts.Set(Txt_RingCenterAlert, FString());
				}
			}

			// 2. Update Square Hotbar Slots Active Frame (4th square = hands-free Headlamp on/off state, 5th, 6th and 8th = soil vacuum, chainsaw and throw net once owned)
			const int32 ToolSlot = Prisoner->GetEquippedToolSlot();
			const bool bHeadlampOn = Prisoner->IsFlashlightOn();
			const bool bSoilVacuum = Prisoner->GetStashComponent() && Prisoner->GetStashComponent()->HasSoilVacuum();
			const bool bChainSaw = Prisoner->GetStashComponent() && Prisoner->GetStashComponent()->HasChainSaw();
			const bool bFishingNet = Prisoner->GetStashComponent() && Prisoner->GetStashComponent()->HasFishingNet();
			// G-126: 7 is there while he has cigarettes, and lit while one is in his hand
			const UCOMP_Smoking* Smoking = Prisoner->GetSmokingComponent();
			const uint8 SmokeSlot = Smoking->IsOut() ? 2 : Smoking->CountInPocket() > 0 ? 1 : 0;
			int32 OwnedSlots = 0; // G-150: a tool he has not taken yet has no square
			for (int32 Tool = UCOMP_PrisonerTools::Pick; Tool <= UCOMP_PrisonerTools::Lamp; ++Tool)
			{
				OwnedSlots |= Prisoner->GetToolsComponent()->HasTool(Tool) ? 1 << Tool : 0;
			}
			if (ToolSlot != CachedEquippedSlot || bHeadlampOn != CachedFlashlightOn || bSoilVacuum != CachedSoilVacuum || bChainSaw != CachedChainSaw || bFishingNet != CachedFishingNet
				|| SmokeSlot != CachedSmokeSlot || OwnedSlots != CachedOwnedSlots)
			{
				CachedSmokeSlot = SmokeSlot;
				CachedOwnedSlots = OwnedSlots;
				for (int32 Tool = UCOMP_PrisonerTools::Pick; Tool <= UCOMP_PrisonerTools::Lamp; ++Tool)
				{
					if (UWidget* ToolCol = WidgetTree->FindWidget(*FString::Printf(TEXT("HotbarCol_%d"), Tool + 1)))
					{
						ToolCol->SetVisibility((OwnedSlots & (1 << Tool)) ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
					}
				}
				if (UWidget* SmokeCol = WidgetTree->FindWidget(TEXT("HotbarCol_7")))
				{
					SmokeCol->SetVisibility(SmokeSlot > 0 ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
				}
				CachedEquippedSlot = ToolSlot;
				CachedFlashlightOn = bHeadlampOn;
				CachedSoilVacuum = bSoilVacuum;
				CachedChainSaw = bChainSaw;
				CachedFishingNet = bFishingNet;
				if (UWidget* NetCol = WidgetTree->FindWidget(TEXT("HotbarCol_8")))
				{
					NetCol->SetVisibility(bFishingNet ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
				}
				if (UWidget* VacuumCol = WidgetTree->FindWidget(TEXT("HotbarCol_5")))
				{
					VacuumCol->SetVisibility(bSoilVacuum ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
				}
				if (UWidget* SawCol = WidgetTree->FindWidget(TEXT("HotbarCol_6")))
				{
					SawCol->SetVisibility(bChainSaw ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
				}

				for (int32 Idx = 0; Idx < HotbarSlotBgs.Num(); ++Idx)
				{
					if (UImage* DynIcon = Cast<UImage>(WidgetTree->FindWidget(*FString::Printf(TEXT("HotbarSlotIcon_%d"), Idx + 1))))
					{
						// Show icon automatically when the player's tool component exists in-game
						DynIcon->SetVisibility(Prisoner->FindComponentByClass<UCOMP_PrisonerTools>() ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
					}
					const bool bActive = Idx == 3 ? bHeadlampOn : Idx == 6 ? SmokeSlot == 2 : ToolSlot == Idx + 1;
					if (UImage* BgImg = HotbarSlotBgs[Idx])
					{
						BgImg->SetBrush(MakeSlotBrush(bActive));
					}
					if (HotbarSlotBorders.IsValidIndex(Idx) && HotbarSlotBorders[Idx])
					{
						FRocketYardUIBuilder::SetKeyCapLit(HotbarSlotBorders[Idx], bActive, 1.f);
					}
				}
			}

			// 3. Stash, Coins, Suspicion & Live Inventory Refresh
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				if (Txt_PersonalCash)
				{
					HudTexts.Set(Txt_PersonalCash, FString::Printf(TEXT("KISISEL: $%d"), Stash->PersonalBlackMarketCoins));
				}

				int32 TotalItems = 0;
				for (const FInventoryItemData& It : Stash->SecretStash) { TotalItems += FMath::Max(1, It.Quantity); }

				if (Txt_TabBadgeCount)
				{
					HudTexts.Set(Txt_TabBadgeCount, FString::Printf(TEXT("%d"), TotalItems));
				}

				TrackInventoryChangesForLootPop(Stash);

				if (Bar_Suspicion)
				{
					const float SuspPct = FMath::Clamp(Stash->SuspicionLevel / 100.f, 0.f, 1.f);
					Bar_Suspicion->SetPercent(SuspPct);
					Bar_Suspicion->SetVisibility(ESlateVisibility::Visible);
				}

				if (Bar_Oxygen)
				{
					const bool bShowOxygen = Stash->bIsUnderwater || Stash->CurrentOxygen < Stash->MaxOxygen;
					Bar_Oxygen->SetVisibility(bShowOxygen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
					const float OxyPercent = Stash->MaxOxygen > 0.f ? (Stash->CurrentOxygen / Stash->MaxOxygen) : 1.f;
					Bar_Oxygen->SetPercent(FMath::Clamp(OxyPercent, 0.f, 1.f));
				}

				if (bIsInventoryOpen)
				{
					InventoryRefreshTimer -= InDeltaTime;
					if (InventoryRefreshTimer <= 0.f)
					{
						InventoryRefreshTimer = 0.20f;
						RefreshInventoryGrid(Stash);
					}
				}
			}
		}
	}

	if (RadialTimeRemaining > 0.f)
	{
		RadialTimeRemaining -= InDeltaTime;
		if (RadialTimeRemaining <= 0.f && RadialProgressRoot)
		{
			RadialProgressRoot->SetVisibility(ESlateVisibility::Collapsed);
		}
	}

	if (HazardTimeRemaining > 0.f)
	{
		HazardTimeRemaining -= InDeltaTime;
		if (HazardTimeRemaining <= 0.f && HazardStampRoot)
		{
			HazardStampRoot->SetVisibility(ESlateVisibility::Collapsed);
		}
	}

	if (LootPopTimeRemaining > 0.f)
	{
		LootPopTimeRemaining -= InDeltaTime;
		if (LootPopRoot)
		{
			const float Alpha = FMath::Clamp(LootPopTimeRemaining / 2.2f, 0.f, 1.f);
			if (UCanvasPanelSlot* LSlot = Cast<UCanvasPanelSlot>(LootPopRoot->Slot))
			{
				const float RiseY = -110.f - ((1.f - Alpha) * 18.f);
				LSlot->SetPosition(FVector2D(528.f, RiseY));
			}
			LootPopRoot->SetRenderOpacity(FMath::Min(1.f, Alpha * 2.5f));
			if (LootPopTimeRemaining <= 0.f)
			{
				LootPopRoot->SetVisibility(ESlateVisibility::Collapsed);
			}
		}
	}
}
