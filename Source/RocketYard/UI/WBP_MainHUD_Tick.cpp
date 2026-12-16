// Per-frame update of every HUD part (NativeTick)
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "Player/COMP_PrisonerTools.h"

void UWBP_MainHUDBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	TickNotifications(InDeltaTime);
	TickFeedback(InDeltaTime);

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
			Txt_PhaseTimer->SetText(FText::FromString(FString::Printf(TEXT("%02d:%02d"), Minutes, Seconds)));
		}

		if (Txt_DayNumber)
		{
			Txt_DayNumber->SetText(FText::FromString(FString::Printf(TEXT("GUN %d"), IslandState->CurrentDay)));
		}
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		// Concept A Riveted [E] Interact Card Trace (or Held Flopping Fish double-slap prompt!)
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
					RawPrompt = FText::FromString(FString::Printf(TEXT("BALIGI TOKATLA (%d/2)"), DoneSlaps));
					bShowPrompt = true;
					bForceBarOnly = true;
					MatProgress = static_cast<float>(DoneSlaps) / 2.f;
				}
			}

			if (!bShowPrompt && !bIsInventoryOpen)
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
											Txt_InteractWood->SetText(FText::FromString(FString::Printf(TEXT("%d/8"), WoodDone)));
											Txt_InteractWood->SetColorAndOpacity(FSlateColor(WoodDone >= 8 ? Col_CashGreen : Col_WarmCream));
										}
										if (Txt_InteractMetal)
										{
											Txt_InteractMetal->SetText(FText::FromString(FString::Printf(TEXT("%d/4"), MetalDone)));
											Txt_InteractMetal->SetColorAndOpacity(FSlateColor(MetalDone >= 4 ? Col_CashGreen : Col_WarmCream));
										}
										if (Txt_InteractTallow)
										{
											Txt_InteractTallow->SetText(FText::FromString(FString::Printf(TEXT("%d/1"), TallowDone)));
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

			if (bShowPrompt)
			{
				FString TitleStr = RawPrompt.ToString().TrimStartAndEnd();
				if (TitleStr.StartsWith(TEXT("[E] ")))
				{
					TitleStr = TitleStr.Mid(4);
				}
				Txt_InteractPrompt->SetText(FText::FromString(TitleStr.ToUpper()));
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
			InteractCardRoot->SetVisibility(bShowPrompt ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
		}

		// F5-06: the corn click order stays on screen while it runs (from the replicated order)
		if (ACH_Prisoner* HarvestPrisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerTools* HarvestTools = HarvestPrisoner->GetToolsComponent())
			{
				if (HarvestTools->IsHarvesting() && HarvestTools->GetHarvestSequence().Num() > 0)
				{
					ShowWorkProgress(HarvestTools->GetHarvestLabel(), static_cast<float>(HarvestTools->GetHarvestStep()) / HarvestTools->GetHarvestSequence().Num());
				}
			}
		}

		// Concept C Modern Speedometer Fishing Tension Dial while pulling a catch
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
						if (Txt_FishingGaugeHeader) { Txt_FishingGaugeHeader->SetText(FText::FromString(TEXT("ISIRDI! HEMEN [SOL TIK]!"))); Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_CashGreen)); }
						if (Txt_FishZoneBadge) { Txt_FishZoneBadge->SetText(FText::FromString(TEXT("SIMDI!"))); Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_CashGreen)); }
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
							if (Spd < 0.32f)
							{
								Txt_FishingGaugeHeader->SetText(FText::FromString(TEXT("COK YAVAS! [SOL TIK] BAS!")));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_FadedRed));
								Txt_FishZoneBadge->SetText(FText::FromString(TEXT("YAVAS!")));
								Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_FadedRed));
							}
							else if (Spd > 0.68f)
							{
								Txt_FishingGaugeHeader->SetText(FText::FromString(TEXT("COK HIZLI! [SOL TIK] BIRAK!")));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_FadedRed));
								Txt_FishZoneBadge->SetText(FText::FromString(TEXT("GERGIN!")));
								Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_FadedRed));
							}
							else
							{
								Txt_FishingGaugeHeader->SetText(FText::FromString(TEXT("ORTA HIZ • DENGEYI KORU!")));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_CashGreen));
								Txt_FishZoneBadge->SetText(FText::FromString(TEXT("DENGE")));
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
				Txt_HudCash->SetText(FText::FromString(FString::Printf(TEXT("CEP: $%d   |   KASA: $%d"), Pocket, Shared)));
			}
			if (DualRingMID)
			{
				float LeftPct = Prisoner->GetHealthPercent();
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
					Txt_RingHealthPct->SetText(FText::FromString(FString::Printf(
						TEXT("%s\n(%d%%)"), bOxy ? TEXT("OKSIJEN") : TEXT("CAN"), FMath::RoundToInt(LeftPct * 100.f))));
				}
				if (Txt_RingStaminaPct)
				{
					Txt_RingStaminaPct->SetText(FText::FromString(FString::Printf(
						TEXT("STAMINA\n(%d%%)"), FMath::RoundToInt(StaminaPct * 100.f))));
				}
			}

			if (Txt_RingCenterAlert)
			{
				if (Prisoner->IsTased())
				{
					Txt_RingCenterAlert->SetText(FText::FromString(TEXT("SOK!")));
					Txt_RingCenterAlert->SetColorAndOpacity(FSlateColor(Col_FadedRed));
				}
				else if (Prisoner->IsStaminaExhausted())
				{
					Txt_RingCenterAlert->SetText(FText::FromString(TEXT("YORGUN")));
					Txt_RingCenterAlert->SetColorAndOpacity(FSlateColor(Col_MustardGold));
				}
				else
				{
					Txt_RingCenterAlert->SetText(FText::GetEmpty());
				}
			}

			// 2. Update 4 Square Hotbar Slots Active Frame
			const int32 ToolSlot = Prisoner->GetEquippedToolSlot();
			const bool bAxeMode = Prisoner->IsPickAxeInAxeMode();
			if (ToolSlot != CachedEquippedSlot || bAxeMode != CachedAxeMode)
			{
				CachedEquippedSlot = ToolSlot;
				CachedAxeMode = bAxeMode;

				for (int32 Idx = 0; Idx < HotbarSlotBgs.Num(); ++Idx)
				{
					const bool bActive = (ToolSlot == (Idx + 1));
					if (UImage* BgImg = HotbarSlotBgs[Idx])
					{
						if (UTexture2D* SlotTex = bActive ? Tex_SlotActive.Get() : Tex_SlotNormal.Get())
						{
							FSlateBrush Brush;
							Brush.SetResourceObject(SlotTex);
							Brush.ImageSize = FVector2D(68.f, 68.f);
							Brush.DrawAs = ESlateBrushDrawType::Image;
							BgImg->SetBrush(Brush);
						}
					}
					if (HotbarSlotBorders.IsValidIndex(Idx) && HotbarSlotBorders[Idx])
					{
						FSlateBrush KB;
						KB.DrawAs = ESlateBrushDrawType::RoundedBox;
						KB.TintColor = FSlateColor(bActive
							? FLinearColor::FromSRGBColor(FColor(218, 170, 56, 255))
							: FLinearColor::FromSRGBColor(FColor(36, 40, 44, 245)));
						KB.OutlineSettings.CornerRadii = FVector4(3.f, 3.f, 3.f, 3.f);
						KB.OutlineSettings.RoundingType = ESlateBrushRoundingType::FixedRadius;
						KB.OutlineSettings.Width = 1.f;
						KB.OutlineSettings.Color = FSlateColor(bActive
							? FLinearColor::FromSRGBColor(FColor(110, 80, 24, 255))
							: FLinearColor::FromSRGBColor(FColor(92, 96, 102, 245)));
						KB.OutlineSettings.bUseBrushTransparency = false;
						HotbarSlotBorders[Idx]->SetBrush(KB);
						if (UTextBlock* Kt = Cast<UTextBlock>(HotbarSlotBorders[Idx]->GetContent()))
						{
							Kt->SetColorAndOpacity(FSlateColor(bActive
								? FLinearColor::FromSRGBColor(FColor(24, 20, 14, 255))
								: Col_WarmCream));
						}
					}
				}

				if (Txt_Slot1ModeBadge)
				{
					Txt_Slot1ModeBadge->SetVisibility(ESlateVisibility::Collapsed);
				}
			}

			// 3. Stash, Coins, Suspicion & Live Inventory Refresh
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				if (Txt_PersonalCash)
				{
					Txt_PersonalCash->SetText(FText::FromString(FString::Printf(TEXT("KISISEL: $%d"), Stash->PersonalBlackMarketCoins)));
				}

				int32 TotalItems = 0;
				for (const FInventoryItemData& It : Stash->LegalBasket) { TotalItems += FMath::Max(1, It.Quantity); }
				for (const FInventoryItemData& It : Stash->SecretStash) { TotalItems += FMath::Max(1, It.Quantity); }

				if (Txt_TabBadgeCount)
				{
					Txt_TabBadgeCount->SetText(FText::FromString(FString::Printf(TEXT("%d"), TotalItems)));
				}

				TrackInventoryChangesForLootPop(Stash);

				if (Bar_Suspicion)
				{
					const float SuspPct = FMath::Clamp(Stash->SuspicionLevel / 100.f, 0.f, 1.f);
					const bool bShowSusp = SuspPct > 0.01f;
					Bar_Suspicion->SetPercent(SuspPct);
					Bar_Suspicion->SetVisibility(bShowSusp ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
					if (Txt_SuspicionLabel)
					{
						Txt_SuspicionLabel->SetVisibility(bShowSusp ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
						if (bShowSusp)
						{
							const int32 SuspInt = FMath::RoundToInt(Stash->SuspicionLevel);
							Txt_SuspicionLabel->SetText(FText::FromString(SuspInt >= 50
								? FString::Printf(TEXT("YUKSEK SUPHE: %%%d!"), SuspInt)
								: FString::Printf(TEXT("SUPHE: %%%d"), SuspInt)));
							Txt_SuspicionLabel->SetColorAndOpacity(FSlateColor(SuspInt >= 50 ? Col_FadedRed : Col_MustardGold));
						}
					}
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
