#include "UI/WBP_MatchEndBase.h"
#include "Core/RY_SaveSubsystem.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/SteamLobbySubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

TSharedRef<SWidget> UWBP_MatchEndBase::RebuildWidget()
{
	if (WidgetTree && (!WidgetTree->RootWidget || !WidgetTree->FindWidget(TEXT("Btn_PlayAgain"))))
	{
		WidgetTree->RootWidget = nullptr;
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_MatchEndBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(520.f, 320.f));
	if (!Box)
	{
		return;
	}

	Txt_ResultTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ResultTitle"), TEXT("MAÇ SONUCU"), 28, RYStyle::TextMain);
	Txt_ResultTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ResultTitle, 10.f);

	Txt_ResultReason = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ResultReason"), TEXT(""), 18, RYStyle::TextDim);
	Txt_ResultReason->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ResultReason, 10.f);

	Btn_PlayAgain = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PlayAgain"), TEXT("Tekrar Oyna"), RYStyle::GoodFill);
	FRocketYardUIBuilder::AddToVBox(Box, Btn_PlayAgain, 8.f);

	Btn_ReturnToMenu = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_ReturnToMenu"), TEXT("Menüye Dön"));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_ReturnToMenu, 8.f);
}

bool UWBP_MatchEndBase::IsHostOrSolo() const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	const ENetMode NetMode = World->GetNetMode();
	return NetMode == NM_ListenServer || NetMode == NM_Standalone;
}

void UWBP_MatchEndBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_PlayAgain)
	{
		Btn_PlayAgain->OnClicked.AddDynamic(this, &UWBP_MatchEndBase::HandlePlayAgainClicked);
		Btn_PlayAgain->SetVisibility(IsHostOrSolo() ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}
	if (Btn_ReturnToMenu)
	{
		Btn_ReturnToMenu->OnClicked.AddDynamic(this, &UWBP_MatchEndBase::HandleReturnClicked);
		if (UTextBlock* ReturnLbl = Cast<UTextBlock>(Btn_ReturnToMenu->GetChildAt(0)))
		{
			ReturnLbl->SetText(FText::FromString(TEXT("Menüye Dön")));
		}
	}
}

void UWBP_MatchEndBase::NativeDestruct()
{
	if (Btn_PlayAgain)
	{
		Btn_PlayAgain->OnClicked.RemoveDynamic(this, &UWBP_MatchEndBase::HandlePlayAgainClicked);
	}
	if (Btn_ReturnToMenu)
	{
		Btn_ReturnToMenu->OnClicked.RemoveDynamic(this, &UWBP_MatchEndBase::HandleReturnClicked);
	}

	Super::NativeDestruct();
}

void UWBP_MatchEndBase::InitMatchResult(bool bEscaped, const FText& Reason)
{
	if (Txt_ResultTitle)
	{
		Txt_ResultTitle->SetText(bEscaped
			? FText::FromString(TEXT("ADADAN KAÇTIN!"))
			: FText::FromString(TEXT("KAYBETTİNİZ")));
		Txt_ResultTitle->SetColorAndOpacity(FSlateColor(bEscaped
			? RYStyle::Good
			: RYStyle::Bad));
	}

	if (Txt_ResultReason)
	{
		Txt_ResultReason->SetText(Reason);
	}

	if (Btn_PlayAgain)
	{
		Btn_PlayAgain->SetVisibility(IsHostOrSolo() ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}
}

void UWBP_MatchEndBase::PlayAgain()
{
	UWorld* World = GetWorld();
	if (!World || !IsHostOrSolo())
	{
		return;
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}
	RemoveFromParent();

	if (URY_SaveSubsystem* Saves = URY_SaveSubsystem::GetSaveSubsystem(World))
	{
		Saves->StartNewGame(); // G-96: the save of the island they got away from stays
	}
	const FString MapName = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName());
	if (World->GetNetMode() == NM_ListenServer)
	{
		World->ServerTravel(MapName + TEXT("?listen"));
	}
	else
	{
		UGameplayStatics::OpenLevel(World, FName(*MapName));
	}
}

void UWBP_MatchEndBase::ReturnToMenu()
{
	UWorld* World = GetWorld();
	APlayerController* PC = GetOwningPlayer();

	if (PC)
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}
	RemoveFromParent();

	if (!World)
	{
		return;
	}

	if (UGameInstance* GI = World->GetGameInstance())
	{
		if (USteamLobbySubsystem* LobbySub = GI->GetSubsystem<USteamLobbySubsystem>())
		{
			LobbySub->DestroyCurrentLobby();
		}
	}

	const FString TargetMap = MainMenuMapPath.IsEmpty()
		? FString(TEXT("/Game/Maps/TestMaps/Map_MainMenu"))
		: MainMenuMapPath;

	// Joined client disconnects ONLY itself and loads the main menu locally; host stays in game.
	if (World->GetNetMode() == NM_Client && PC)
	{
		PC->ClientTravel(TargetMap, TRAVEL_Absolute);
		return;
	}

	UGameplayStatics::OpenLevel(World, FName(*TargetMap));
}

void UWBP_MatchEndBase::HandlePlayAgainClicked()
{
	PlayAgain();
}

void UWBP_MatchEndBase::HandleReturnClicked()
{
	ReturnToMenu();
}

void UWBP_MatchEndBase::CloseWindow(ERYWindowCloseReason Reason)
{
	// The end screen stays until the player picks "Tekrar oyna" or "Ana menu"
}
