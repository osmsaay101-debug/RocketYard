#include "UI/WBP_MatchEndBase.h"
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
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_MatchEndBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(520.f, 280.f));
	if (!Box)
	{
		return;
	}

	Txt_ResultTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ResultTitle"), TEXT("MAC SONUCU"), 28, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	Txt_ResultTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ResultTitle, 10.f);

	Txt_ResultReason = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ResultReason"), TEXT(""), 18);
	Txt_ResultReason->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ResultReason, 10.f);

	Btn_ReturnToMenu = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_ReturnToMenu"), TEXT("Yeni Oyun"), FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_ReturnToMenu, 10.f);
}

void UWBP_MatchEndBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_ReturnToMenu)
	{
		Btn_ReturnToMenu->OnClicked.AddDynamic(this, &UWBP_MatchEndBase::HandleReturnClicked);
	}
}

void UWBP_MatchEndBase::NativeDestruct()
{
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
			? FText::FromString(TEXT("ADADAN KACTIN!"))
			: FText::FromString(TEXT("ADADA MAHSUR KALDIN!")));
		Txt_ResultTitle->SetColorAndOpacity(FSlateColor(bEscaped
			? FLinearColor(0.25f, 0.95f, 0.45f, 1.f)
			: FLinearColor(0.95f, 0.25f, 0.25f, 1.f)));
	}

	if (Txt_ResultReason)
	{
		Txt_ResultReason->SetText(Reason);
	}
}

void UWBP_MatchEndBase::ReturnToMenu()
{
	UWorld* World = GetWorld();
	const bool bIsHost = World && World->GetNetMode() == NM_ListenServer;

	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}
	RemoveFromParent();

	if (!World)
	{
		return;
	}

	// The match is over. The host restarts the island and takes everyone along; a guest leaves to an island of their own.
	const FString MapName = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName());
	if (bIsHost)
	{
		World->ServerTravel(MapName + TEXT("?listen"));
		return;
	}
	if (UGameInstance* GI = World->GetGameInstance())
	{
		if (USteamLobbySubsystem* LobbySub = GI->GetSubsystem<USteamLobbySubsystem>())
		{
			LobbySub->DestroyCurrentLobby();
		}
	}
	UGameplayStatics::OpenLevel(World, FName(*MapName));
}

void UWBP_MatchEndBase::HandleReturnClicked()
{
	ReturnToMenu();
}
