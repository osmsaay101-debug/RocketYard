#include "UI/WBP_MainHUDBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/GS_IslandState.h"
#include "Core/InteractableInterface.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

TSharedRef<SWidget> UWBP_MainHUDBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_MainHUDBase::BuildDefaultLayout()
{
	if (!WidgetTree)
	{
		return;
	}

	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("HUDCanvas"));
	WidgetTree->RootWidget = Canvas;

	// Sol ust: Gun, Faz, Saat, Kotalar (Hurda-Pop Koyu Celik Kart)
	UVerticalBox* TopLeft = nullptr;
	FRocketYardUIBuilder::AddAnchoredPanel(
		Canvas, WidgetTree, TEXT("Panel_TopLeft"),
		FVector2D(0.f, 0.f), FVector2D(0.f, 0.f), FVector2D(0.f, 0.f),
		FVector2D(20.f, 20.f), FVector2D(390.f, 138.f), &TopLeft);
	Txt_DayNumber = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DayNumber"), TEXT("GUN 1"), 13, FLinearColor(0.24f, 0.61f, 0.58f, 1.f));
	Txt_PhaseName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseName"), TEXT("Gunduz (Calisma)"), 16, FLinearColor(0.95f, 0.96f, 0.98f, 1.f));
	Txt_PhaseTimer = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseTimer"), TEXT("12:00"), 24, FLinearColor(0.89f, 0.72f, 0.18f, 1.f));
	Txt_QuotaSummary = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaSummary"), TEXT("Kota yukleniyor..."), 13, FLinearColor(0.78f, 0.84f, 0.88f, 1.f));
	FRocketYardUIBuilder::AddToVBox(TopLeft, Txt_DayNumber, 1.f);
	FRocketYardUIBuilder::AddToVBox(TopLeft, Txt_PhaseName, 1.f);
	FRocketYardUIBuilder::AddToVBox(TopLeft, Txt_PhaseTimer, 2.f);
	FRocketYardUIBuilder::AddToVBox(TopLeft, Txt_QuotaSummary, 2.f);

	// Sag ust: Ortak Kasa, Cep, Sepet/Zula, Roket Bar
	UVerticalBox* TopRight = nullptr;
	FRocketYardUIBuilder::AddAnchoredPanel(
		Canvas, WidgetTree, TEXT("Panel_TopRight"),
		FVector2D(1.f, 0.f), FVector2D(1.f, 0.f), FVector2D(1.f, 0.f),
		FVector2D(-20.f, 20.f), FVector2D(310.f, 152.f), &TopRight);
	Txt_SharedVault = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SharedVault"), TEXT("Ortak Kasa: $0"), 15, FLinearColor(0.35f, 0.92f, 0.55f, 1.f));
	Txt_PersonalCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PersonalCash"), TEXT("Cep: $0"), 15, FLinearColor(0.89f, 0.72f, 0.18f, 1.f));
	Txt_BackpackSummary = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_BackpackSummary"), TEXT("Sepet: 0  |  Zula: 0"), 14, FLinearColor(0.85f, 0.42f, 0.15f, 1.f));
	Txt_ActiveNightBoat = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ActiveNightBoat"), TEXT("Gece Teknesi: Bekleniyor"), 12, FLinearColor(0.70f, 0.78f, 0.85f, 1.f));
	Bar_RocketProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_RocketProgress"), FLinearColor(0.24f, 0.61f, 0.58f, 1.f), 0.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Txt_SharedVault, 2.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Txt_PersonalCash, 2.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Txt_BackpackSummary, 2.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Txt_ActiveNightBoat, 2.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Bar_RocketProgress, 3.f);

	// Alt orta: Toast, Suphe/Oksijen Barlari & El Aleti Hotbar
	UVerticalBox* BottomCenter = nullptr;
	FRocketYardUIBuilder::AddAnchoredPanel(
		Canvas, WidgetTree, TEXT("Panel_BottomCenter"),
		FVector2D(0.5f, 1.f), FVector2D(0.5f, 1.f), FVector2D(0.5f, 1.f),
		FVector2D(0.f, -18.f), FVector2D(540.f, 104.f), &BottomCenter);
	Txt_StatusToast = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_StatusToast"), TEXT(""), 15, FLinearColor(0.89f, 0.72f, 0.18f, 1.f));
	Txt_StatusToast->SetJustification(ETextJustify::Center);
	Bar_Suspicion = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Suspicion"), FLinearColor(0.82f, 0.24f, 0.18f, 1.f), 0.f);
	Bar_Oxygen = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Oxygen"), FLinearColor(0.24f, 0.61f, 0.58f, 1.f), 1.f);
	Txt_HotbarStrip = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HotbarStrip"), TEXT("[1] Kazma  [2] Capa  [3] Olta  [4] Fener  [T] Isik"), 13, FLinearColor(0.85f, 0.90f, 0.94f, 1.f));
	Txt_HotbarStrip->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Txt_StatusToast, 2.f);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Bar_Suspicion, 3.f);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Bar_Oxygen, 3.f);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Txt_HotbarStrip, 4.f);

	// Ekran ortasi minimal nisangah noktasi (Crosshair)
	UBorder* CrosshairDot = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CrosshairDot"));
	CrosshairDot->SetBrushColor(FLinearColor(1.f, 1.f, 1.f, 0.85f));
	if (UCanvasPanelSlot* DotSlot = Canvas->AddChildToCanvas(CrosshairDot))
	{
		DotSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		DotSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		DotSlot->SetPosition(FVector2D(0.f, 0.f));
		DotSlot->SetSize(FVector2D(5.f, 5.f));
	}

	// Orta-alt etkilesim istemi ([E] ...)
	Txt_InteractPrompt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_InteractPrompt"), TEXT(""), 18, FLinearColor(0.89f, 0.72f, 0.18f, 1.f));
	Txt_InteractPrompt->SetJustification(ETextJustify::Center);
	Txt_InteractPrompt->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* PromptSlot = Canvas->AddChildToCanvas(Txt_InteractPrompt))
	{
		PromptSlot->SetAnchors(FAnchors(0.5f, 0.58f, 0.5f, 0.58f));
		PromptSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		PromptSlot->SetPosition(FVector2D(0.f, 0.f));
		PromptSlot->SetSize(FVector2D(460.f, 36.f));
	}
}

void UWBP_MainHUDBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Txt_StatusToast)
	{
		Txt_StatusToast->SetVisibility(ESlateVisibility::Collapsed);
	}

	UWorld* World = GetWorld();
	AGS_IslandState* IslandState = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	CachedIslandState = IslandState;

	if (IslandState)
	{
		IslandState->OnPhaseChanged.AddDynamic(this, &UWBP_MainHUDBase::HandlePhaseChanged);
		IslandState->OnDailyQuotasUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleDailyQuotasUpdated);
		IslandState->OnVaultUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleSharedVaultUpdated);
		IslandState->OnNightBoatChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleNightBoatChanged);
		IslandState->OnRocketProgressUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleRocketProgressUpdated);

		RefreshAllFromIslandState();
	}
}

void UWBP_MainHUDBase::NativeDestruct()
{
	if (AGS_IslandState* IslandState = CachedIslandState.Get())
	{
		IslandState->OnPhaseChanged.RemoveDynamic(this, &UWBP_MainHUDBase::HandlePhaseChanged);
		IslandState->OnDailyQuotasUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleDailyQuotasUpdated);
		IslandState->OnVaultUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleSharedVaultUpdated);
		IslandState->OnNightBoatChanged.RemoveDynamic(this, &UWBP_MainHUDBase::HandleNightBoatChanged);
		IslandState->OnRocketProgressUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleRocketProgressUpdated);
	}

	Super::NativeDestruct();
}

void UWBP_MainHUDBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (AGS_IslandState* IslandState = CachedIslandState.Get())
	{
		if (Txt_PhaseTimer)
		{
			const int32 TotalSeconds = FMath::Max(0, FMath::FloorToInt(IslandState->PhaseTimeRemaining));
			const int32 Minutes = TotalSeconds / 60;
			const int32 Seconds = TotalSeconds % 60;
			Txt_PhaseTimer->SetText(FText::FromString(FString::Printf(TEXT("%02d:%02d"), Minutes, Seconds)));
		}

		if (Txt_DayNumber)
		{
			const int32 PlayerCount = FMath::Max(1, IslandState->PlayerArray.Num());
			Txt_DayNumber->SetText(FText::FromString(FString::Printf(TEXT("Gun %d | %d Oyuncu"), IslandState->CurrentDay, PlayerCount)));
		}
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (Txt_InteractPrompt)
		{
			bool bShowPrompt = false;
			if (UWorld* World = GetWorld())
			{
				FVector CamLoc = FVector::ZeroVector;
				FRotator CamRot = FRotator::ZeroRotator;
				PC->GetPlayerViewPoint(CamLoc, CamRot);
				const FVector TraceEnd = CamLoc + (CamRot.Vector() * 260.f);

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
							const FText PromptText = IInteractableInterface::Execute_GetInteractPrompt(HitActor);
							Txt_InteractPrompt->SetText(PromptText);
							bShowPrompt = !PromptText.IsEmpty();
						}
					}
				}
			}
			Txt_InteractPrompt->SetVisibility(bShowPrompt ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
		}

		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (Txt_HotbarStrip)
			{
				const int32 ToolSlot = Prisoner->GetEquippedToolSlot();
				const FString S1 = (ToolSlot == 1)
					? (Prisoner->IsPickAxeInAxeMode() ? TEXT(">>[1] BALTA [R:Cevir]<<") : TEXT(">>[1] KAZMA [R:Cevir]<<"))
					: TEXT("[1] Balta/Kazma");
				const FString S2 = (ToolSlot == 2) ? TEXT(">>[2] CAPA [SolTik:Bic/Sur]<<")  : TEXT("[2] Capa");
				const FString S3 = (ToolSlot == 3) ? TEXT(">>[3] OLTA [SolTik:At/Cek]<<") : TEXT("[3] Olta");
				const FString S4 = (ToolSlot == 4) ? TEXT(">>[4] FENER<<") : TEXT("[4] Fener");
				Txt_HotbarStrip->SetText(FText::FromString(FString::Printf(TEXT("%s   %s   %s   %s   [T] Isik"), *S1, *S2, *S3, *S4)));
			}

			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				if (Txt_PersonalCash)
				{
					Txt_PersonalCash->SetText(FText::FromString(FString::Printf(TEXT("Cep: $%d"), Stash->PersonalBlackMarketCoins)));
				}
				if (Txt_BackpackSummary)
				{
					int32 LegalCnt = 0;
					for (const FInventoryItemData& It : Stash->LegalBasket) { LegalCnt += FMath::Max(1, It.Quantity); }
					int32 SecretCnt = 0;
					for (const FInventoryItemData& It : Stash->SecretStash) { SecretCnt += FMath::Max(1, It.Quantity); }
					Txt_BackpackSummary->SetText(FText::FromString(FString::Printf(TEXT("Sepet: %d  |  Gizli Zula: %d"), LegalCnt, SecretCnt)));
				}
				if (Bar_Suspicion)
				{
					Bar_Suspicion->SetPercent(FMath::Clamp(Stash->SuspicionLevel / 100.f, 0.f, 1.f));
				}
				if (Bar_Oxygen)
				{
					const bool bShowOxygen = Stash->bIsUnderwater || Stash->CurrentOxygen < Stash->MaxOxygen;
					Bar_Oxygen->SetVisibility(bShowOxygen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
					const float OxyPercent = Stash->MaxOxygen > 0.f ? (Stash->CurrentOxygen / Stash->MaxOxygen) : 1.f;
					Bar_Oxygen->SetPercent(FMath::Clamp(OxyPercent, 0.f, 1.f));
				}
			}
		}
	}

	if (ToastTimeRemaining > 0.f)
	{
		ToastTimeRemaining -= InDeltaTime;
		if (ToastTimeRemaining <= 0.f && Txt_StatusToast)
		{
			Txt_StatusToast->SetVisibility(ESlateVisibility::Collapsed);
		}
	}
}

void UWBP_MainHUDBase::ShowStatusToast(const FText& Message, float Duration)
{
	if (!Txt_StatusToast)
	{
		return;
	}

	Txt_StatusToast->SetText(Message);
	Txt_StatusToast->SetVisibility(ESlateVisibility::Visible);
	ToastTimeRemaining = FMath::Max(0.1f, Duration);
}

void UWBP_MainHUDBase::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (!Txt_PhaseName)
	{
		return;
	}

	FString PhaseLabel;
	switch (NewPhase)
	{
	case EDayPhase::Day:
		PhaseLabel = TEXT("Gunduz (Calisma)");
		break;
	case EDayPhase::EveningBridgeCheck:
		PhaseLabel = TEXT("Aksam (Dedektor Kontrol)");
		break;
	case EDayPhase::Night:
		PhaseLabel = TEXT("Gece (Tekneler & Kara Borsa)");
		break;
	default:
		PhaseLabel = TEXT("Bilinmeyen Faz");
		break;
	}
	Txt_PhaseName->SetText(FText::FromString(PhaseLabel));
}

void UWBP_MainHUDBase::HandleDailyQuotasUpdated(const TArray<FResourceQuotaEntry>& Quotas)
{
	if (Txt_QuotaSummary)
	{
		TArray<FString> Parts;
		for (const FResourceQuotaEntry& Entry : Quotas)
		{
			const FString Label = Entry.DisplayName.IsEmpty() ? Entry.ResourceId.ToString() : Entry.DisplayName.ToString();
			Parts.Add(FString::Printf(TEXT("%s: %d/%d"), *Label, Entry.CurrentAmount, Entry.TargetAmount));
		}
		Txt_QuotaSummary->SetText(FText::FromString(Parts.Num() > 0 ? FString::Join(Parts, TEXT(" | ")) : TEXT("Kota bekleniyor")));
	}

	BP_OnQuotasRefreshed(Quotas);
}

void UWBP_MainHUDBase::HandleSharedVaultUpdated(int32 NewVaultCoins)
{
	if (Txt_SharedVault)
	{
		Txt_SharedVault->SetText(FText::FromString(FString::Printf(TEXT("Ortak Kasa: $%d"), NewVaultCoins)));
	}
}

void UWBP_MainHUDBase::HandleNightBoatChanged(FName BoatId, const FText& BoatDisplayName)
{
	if (Txt_ActiveNightBoat)
	{
		const FText Display = BoatId.IsNone()
			? FText::FromString(TEXT("Gece Teknesi: Yok"))
			: FText::FromString(FString::Printf(TEXT("Gece Teknesi: %s"), *BoatDisplayName.ToString()));
		Txt_ActiveNightBoat->SetText(Display);
	}
}

void UWBP_MainHUDBase::HandleRocketProgressUpdated(ERocketStage NewStage, float NewPercent)
{
	if (Bar_RocketProgress)
	{
		Bar_RocketProgress->SetPercent(FMath::Clamp(NewPercent / 100.f, 0.f, 1.f));
	}
}

void UWBP_MainHUDBase::RefreshAllFromIslandState()
{
	AGS_IslandState* IslandState = CachedIslandState.Get();
	if (!IslandState)
	{
		return;
	}

	HandlePhaseChanged(IslandState->CurrentPhase);
	HandleDailyQuotasUpdated(IslandState->DailyQuotas);
	HandleSharedVaultUpdated(IslandState->SharedVaultCoins);
	HandleNightBoatChanged(IslandState->ActiveNightBoatId, IslandState->ActiveNightBoatName);
	HandleRocketProgressUpdated(IslandState->RocketStage, IslandState->RocketProgressPercent);
}
