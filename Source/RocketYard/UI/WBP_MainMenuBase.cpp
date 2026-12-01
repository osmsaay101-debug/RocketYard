#include "UI/WBP_MainMenuBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/CheckBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/SteamLobbySubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"

TSharedRef<SWidget> UWBP_MainMenuBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_MainMenuBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(460.f, 430.f));
	if (!Box)
	{
		return;
	}

	UTextBlock* Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Title"), TEXT("ROCKET YARD - LOBI"), 24, FLinearColor(1.f, 0.78f, 0.2f, 1.f));
	Title->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Title, 8.f);

	Btn_HostLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_HostLobby"), TEXT("Oda Kur (Host)"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_HostLobby, 6.f);

	Btn_JoinLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_JoinLobby"), TEXT("Odaya Katil (Join)"), FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_JoinLobby, 6.f);

	Btn_LeaveLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_LeaveLobby"), TEXT("Lobiden Cik"), FLinearColor(0.68f, 0.22f, 0.22f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_LeaveLobby, 6.f);

	UHorizontalBox* LanRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Row_LAN"));
	Chk_LANMode = FRocketYardUIBuilder::MakeCheckBox(WidgetTree, TEXT("Chk_LANMode"), true);
	UTextBlock* LanLabel = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LANLabel"), TEXT("LAN Modu (Yerel Test)"), 15);
	if (UHorizontalBoxSlot* S1 = LanRow->AddChildToHorizontalBox(Chk_LANMode))
	{
		S1->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
		S1->SetVerticalAlignment(VAlign_Center);
	}
	if (UHorizontalBoxSlot* S2 = LanRow->AddChildToHorizontalBox(LanLabel))
	{
		S2->SetVerticalAlignment(VAlign_Center);
	}
	FRocketYardUIBuilder::AddToVBox(Box, LanRow, 6.f, HAlign_Left);

	Txt_LobbyStatus = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LobbyStatus"), TEXT("Hazir."), 15, FLinearColor(0.75f, 0.88f, 1.f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_LobbyStatus, 6.f);

	Txt_PlayerList = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PlayerList"), TEXT("Oyuncular: -"), 14, FLinearColor(0.85f, 0.85f, 0.85f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_PlayerList, 4.f);
}

void UWBP_MainMenuBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_HostLobby)
	{
		Btn_HostLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleHostClicked);
	}
	if (Btn_JoinLobby)
	{
		Btn_JoinLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleJoinClicked);
	}
	if (Btn_LeaveLobby)
	{
		Btn_LeaveLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleLeaveClicked);
	}

	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		LobbySub->OnLobbyCreateComplete.AddDynamic(this, &UWBP_MainMenuBase::HandleLobbyCreateComplete);
		LobbySub->OnLobbyJoinComplete.AddDynamic(this, &UWBP_MainMenuBase::HandleLobbyJoinComplete);
	}

	RefreshLobbyPlayerList();
}

void UWBP_MainMenuBase::NativeDestruct()
{
	if (Btn_HostLobby)
	{
		Btn_HostLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleHostClicked);
	}
	if (Btn_JoinLobby)
	{
		Btn_JoinLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleJoinClicked);
	}
	if (Btn_LeaveLobby)
	{
		Btn_LeaveLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLeaveClicked);
	}

	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		LobbySub->OnLobbyCreateComplete.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLobbyCreateComplete);
		LobbySub->OnLobbyJoinComplete.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLobbyJoinComplete);
	}

	Super::NativeDestruct();
}

void UWBP_MainMenuBase::RefreshLobbyPlayerList()
{
	if (!Txt_PlayerList)
	{
		return;
	}

	UWorld* World = GetWorld();
	AGameStateBase* GameState = World ? World->GetGameState() : nullptr;
	if (!GameState)
	{
		Txt_PlayerList->SetText(FText::FromString(TEXT("Oyuncular: -")));
		return;
	}

	TArray<FString> Names;
	for (APlayerState* PS : GameState->PlayerArray)
	{
		if (PS)
		{
			Names.Add(PS->GetPlayerName());
		}
	}

	const FString Combined = Names.Num() > 0 ? FString::Join(Names, TEXT("\n")) : TEXT("Henuz oyuncu yok");
	Txt_PlayerList->SetText(FText::FromString(Combined));
}

void UWBP_MainMenuBase::HandleHostClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		SetStatusText(FText::FromString(TEXT("Oda kuruluyor...")));
		LobbySub->CreateLobby(DefaultMaxPlayers, IsLANChecked());
	}
}

void UWBP_MainMenuBase::HandleJoinClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		SetStatusText(FText::FromString(TEXT("Oda araniyor...")));
		LobbySub->FindAndJoinFirstLobby(IsLANChecked());
	}
}

void UWBP_MainMenuBase::HandleLeaveClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		LobbySub->DestroyCurrentLobby();
		SetStatusText(FText::FromString(TEXT("Lobi kapatildi.")));
	}
}

void UWBP_MainMenuBase::HandleLobbyCreateComplete(bool bSuccess)
{
	SetStatusText(bSuccess
		? FText::FromString(TEXT("Oda kuruldu, haritaya geciliyor..."))
		: FText::FromString(TEXT("Oda kurulamadi.")));
}

void UWBP_MainMenuBase::HandleLobbyJoinComplete(bool bSuccess)
{
	SetStatusText(bSuccess
		? FText::FromString(TEXT("Odaya baglanildi!"))
		: FText::FromString(TEXT("Uygun oda bulunamadi.")));
}

USteamLobbySubsystem* UWBP_MainMenuBase::GetLobbySubsystem() const
{
	UGameInstance* GI = GetGameInstance();
	return GI ? GI->GetSubsystem<USteamLobbySubsystem>() : nullptr;
}

bool UWBP_MainMenuBase::IsLANChecked() const
{
	return Chk_LANMode ? Chk_LANMode->IsChecked() : false;
}

void UWBP_MainMenuBase::SetStatusText(const FText& Status)
{
	if (Txt_LobbyStatus)
	{
		Txt_LobbyStatus->SetText(Status);
	}
}
