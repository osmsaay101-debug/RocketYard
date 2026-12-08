#include "UI/WBP_MainHUDBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Cave/CaveNoiseManager.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/GS_IslandState.h"
#include "Core/InteractableInterface.h"
#include "Engine/World.h"
#include "EngineUtils.h"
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

	// Sol ust: Gun, Faz, Saat, Kotalar
	UVerticalBox* TopLeft = nullptr;
	FRocketYardUIBuilder::AddAnchoredPanel(
		Canvas, WidgetTree, TEXT("Panel_TopLeft"),
		FVector2D(0.f, 0.f), FVector2D(0.f, 0.f), FVector2D(0.f, 0.f),
		FVector2D(20.f, 20.f), FVector2D(430.f, 150.f), &TopLeft);
	Txt_DayNumber = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DayNumber"), TEXT("Gun 1"), 16, FLinearColor(0.8f, 0.9f, 1.f, 1.f));
	Txt_PhaseName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseName"), TEXT("Gunduz (Calisma)"), 18);
	Txt_PhaseTimer = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseTimer"), TEXT("12:00"), 24, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	Txt_QuotaSummary = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaSummary"), TEXT("Kotalar yukleniyor..."), 14);
	FRocketYardUIBuilder::AddToVBox(TopLeft, Txt_DayNumber, 2.f);
	FRocketYardUIBuilder::AddToVBox(TopLeft, Txt_PhaseName, 2.f);
	FRocketYardUIBuilder::AddToVBox(TopLeft, Txt_PhaseTimer, 2.f);
	FRocketYardUIBuilder::AddToVBox(TopLeft, Txt_QuotaSummary, 2.f);

	// Sag ust: Ortak Kasa, Cep, Gece Teknesi, Roket Bar
	UVerticalBox* TopRight = nullptr;
	FRocketYardUIBuilder::AddAnchoredPanel(
		Canvas, WidgetTree, TEXT("Panel_TopRight"),
		FVector2D(1.f, 0.f), FVector2D(1.f, 0.f), FVector2D(1.f, 0.f),
		FVector2D(-20.f, 20.f), FVector2D(330.f, 150.f), &TopRight);
	Txt_SharedVault = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SharedVault"), TEXT("Ortak Kasa: $0"), 16, FLinearColor(0.4f, 1.f, 0.6f, 1.f));
	Txt_PersonalCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PersonalCash"), TEXT("Cep: $0"), 16, FLinearColor(1.f, 0.9f, 0.4f, 1.f));
	Txt_ActiveNightBoat = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ActiveNightBoat"), TEXT("Gece Teknesi: Yok"), 14);
	Bar_RocketProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_RocketProgress"), FLinearColor(0.2f, 0.8f, 1.f, 1.f), 0.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Txt_SharedVault, 3.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Txt_PersonalCash, 3.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Txt_ActiveNightBoat, 3.f);
	FRocketYardUIBuilder::AddToVBox(TopRight, Bar_RocketProgress, 4.f);

	// Alt orta: Toast, Suphe Bari, Oksijen Bari
	UVerticalBox* BottomCenter = nullptr;
	FRocketYardUIBuilder::AddAnchoredPanel(
		Canvas, WidgetTree, TEXT("Panel_BottomCenter"),
		FVector2D(0.5f, 1.f), FVector2D(0.5f, 1.f), FVector2D(0.5f, 1.f),
		FVector2D(0.f, -20.f), FVector2D(480.f, 115.f), &BottomCenter);
	Txt_StatusToast = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_StatusToast"), TEXT(""), 16, FLinearColor(1.f, 0.85f, 0.2f, 1.f));
	Txt_StatusToast->SetJustification(ETextJustify::Center);
	Txt_CaveAlert = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_CaveAlert"), TEXT(""), 14, FLinearColor(1.f, 0.45f, 0.18f, 1.f));
	Txt_CaveAlert->SetJustification(ETextJustify::Center);
	Txt_CaveAlert->SetVisibility(ESlateVisibility::Collapsed);
	Txt_VoiceEffect = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_VoiceEffect"), TEXT(""), 14, FLinearColor(0.45f, 0.92f, 1.f, 1.f));
	Txt_VoiceEffect->SetJustification(ETextJustify::Center);
	Txt_VoiceEffect->SetVisibility(ESlateVisibility::Collapsed);
	Bar_Suspicion = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Suspicion"), FLinearColor(0.95f, 0.35f, 0.15f, 1.f), 0.f);
	Bar_Oxygen = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Oxygen"), FLinearColor(0.25f, 0.75f, 1.f, 1.f), 1.f);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Txt_VoiceEffect, 2.f);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Txt_CaveAlert, 2.f);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Txt_StatusToast, 3.f);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Bar_Suspicion, 3.f);
	FRocketYardUIBuilder::AddToVBox(BottomCenter, Bar_Oxygen, 3.f);

	// Orta-alt etkilesim istemi ([E] ...)
	Txt_InteractPrompt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_InteractPrompt"), TEXT(""), 18, FLinearColor::White);
	Txt_InteractPrompt->SetJustification(ETextJustify::Center);
	Txt_InteractPrompt->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* PromptSlot = Canvas->AddChildToCanvas(Txt_InteractPrompt))
	{
		PromptSlot->SetAnchors(FAnchors(0.5f, 0.65f, 0.5f, 0.65f));
		PromptSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		PromptSlot->SetPosition(FVector2D(0.f, 0.f));
		PromptSlot->SetSize(FVector2D(460.f, 40.f));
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
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				if (Txt_PersonalCash)
				{
					Txt_PersonalCash->SetText(FText::FromString(FString::Printf(TEXT("Cep: $%d"), Stash->PersonalBlackMarketCoins)));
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
				if (Txt_VoiceEffect)
				{
					if (Stash->VoiceEffectTimeRemaining > 0.5f && FMath::Abs(Stash->VoicePitchSemitones) > 0.5f)
					{
						const int32 Secs = FMath::CeilToInt(Stash->VoiceEffectTimeRemaining);
						const int32 M = Secs / 60;
						const int32 S = Secs % 60;
						const bool bHelium = Stash->VoicePitchSemitones > 0.f;
						const FString Label = bHelium
							? FString::Printf(TEXT("SES: HELYUM (+%.0f st) %02d:%02d%s"), Stash->VoicePitchSemitones, M, S, Stash->bIsInsideCave ? TEXT("") : TEXT(" [Disarda 2x Hizli]"))
							: FString::Printf(TEXT("SES: SF6 KALIN (%.0f st) %02d:%02d%s"), Stash->VoicePitchSemitones, M, S, Stash->bIsInsideCave ? TEXT("") : TEXT(" [Disarda 2x Hizli]"));
						Txt_VoiceEffect->SetText(FText::FromString(Label));
						Txt_VoiceEffect->SetColorAndOpacity(FSlateColor(bHelium ? FLinearColor(0.35f, 0.95f, 1.f, 1.f) : FLinearColor(0.82f, 0.50f, 1.f, 1.f)));
						Txt_VoiceEffect->SetVisibility(ESlateVisibility::Visible);
					}
					else
					{
						Txt_VoiceEffect->SetVisibility(ESlateVisibility::Collapsed);
					}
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

	if (Txt_CaveAlert)
	{
		NoiseLookupTimer -= InDeltaTime;
		if (!CachedNoiseManager.IsValid() && NoiseLookupTimer <= 0.f)
		{
			NoiseLookupTimer = 1.0f;
			if (UWorld* World = GetWorld())
			{
				for (TActorIterator<ACaveNoiseManager> It(World); It; ++It)
				{
					CachedNoiseManager = *It;
					break;
				}
			}
		}

		if (ACaveNoiseManager* NoiseMgr = CachedNoiseManager.Get())
		{
			if (NoiseMgr->bCaveInActive)
			{
				Txt_CaveAlert->SetText(FText::FromString(TEXT("GOCUK AKTIF! Cikisi kazarak ac!")));
				Txt_CaveAlert->SetVisibility(ESlateVisibility::Visible);
			}
			else if (NoiseMgr->CaveInstability >= 5.f)
			{
				const int32 Pct = FMath::RoundToInt(NoiseMgr->CaveInstability);
				Txt_CaveAlert->SetText(FText::FromString(FString::Printf(TEXT("Magara Dengesizligi: %%%d"), Pct)));
				Txt_CaveAlert->SetVisibility(ESlateVisibility::Visible);
			}
			else
			{
				Txt_CaveAlert->SetVisibility(ESlateVisibility::Collapsed);
			}
		}
		else
		{
			Txt_CaveAlert->SetVisibility(ESlateVisibility::Collapsed);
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
