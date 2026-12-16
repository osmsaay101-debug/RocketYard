#include "UI/WBP_ConnectionError.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/SteamLobbySubsystem.h"
#include "Engine/GameInstance.h"
#include "InputCoreTypes.h"

TSharedRef<SWidget> UWBP_ConnectionError::RebuildWidget()
{
	if (WidgetTree && (!WidgetTree->RootWidget || !WidgetTree->FindWidget(TEXT("Btn_ErrorOk"))))
	{
		WidgetTree->RootWidget = nullptr;
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_ConnectionError::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(520.f, 290.f));
	if (!Box)
	{
		return;
	}

	Txt_ErrorTitle = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("Txt_ErrorTitle"),
		TEXT("BAĞLANTI HATASI"),
		24, FLinearColor(0.96f, 0.30f, 0.28f, 1.f));
	Txt_ErrorTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ErrorTitle, 8.f);

	Txt_ErrorReason = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("Txt_ErrorReason"),
		TEXT("Bağlantı kesildi"),
		18, FLinearColor(0.95f, 0.96f, 0.98f, 1.f));
	Txt_ErrorReason->SetJustification(ETextJustify::Center);
	Txt_ErrorReason->SetAutoWrapText(true);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ErrorReason, 10.f);

	Txt_ErrorDetail = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("Txt_ErrorDetail"),
		TEXT(""),
		11, FLinearColor(0.65f, 0.72f, 0.80f, 1.f));
	Txt_ErrorDetail->SetJustification(ETextJustify::Center);
	Txt_ErrorDetail->SetAutoWrapText(true);
	Txt_ErrorDetail->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ErrorDetail, 4.f);

	Btn_ErrorOk = FRocketYardUIBuilder::MakeButton(
		WidgetTree, TEXT("Btn_ErrorOk"),
		TEXT("TAMAM"),
		FLinearColor(0.20f, 0.38f, 0.62f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_ErrorOk, 10.f);
}

void UWBP_ConnectionError::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);

	if (Btn_ErrorOk)
	{
		Btn_ErrorOk->OnClicked.RemoveDynamic(this, &UWBP_ConnectionError::HandleOkClicked);
		Btn_ErrorOk->OnClicked.AddDynamic(this, &UWBP_ConnectionError::HandleOkClicked);
	}

	ApplyCachedError();
}

void UWBP_ConnectionError::NativeDestruct()
{
	if (Btn_ErrorOk)
	{
		Btn_ErrorOk->OnClicked.RemoveDynamic(this, &UWBP_ConnectionError::HandleOkClicked);
	}
	Super::NativeDestruct();
}

FReply UWBP_ConnectionError::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();
	if (Key == EKeys::Escape || Key == EKeys::Enter)
	{
		DismissError();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_ConnectionError::InitError(const FText& Reason, const FString& Detail)
{
	CachedReason = Reason;
	CachedDetail = Detail;
	ApplyCachedError();
}

void UWBP_ConnectionError::ApplyCachedError()
{
	if (Txt_ErrorReason)
	{
		Txt_ErrorReason->SetText(CachedReason.IsEmpty() ? FText::FromString(TEXT("Bağlantı kesildi")) : CachedReason);
	}
	if (Txt_ErrorDetail)
	{
		const FString Trimmed = CachedDetail.TrimStartAndEnd();
		if (Trimmed.IsEmpty())
		{
			Txt_ErrorDetail->SetVisibility(ESlateVisibility::Collapsed);
		}
		else
		{
			Txt_ErrorDetail->SetText(FText::FromString(Trimmed));
			Txt_ErrorDetail->SetVisibility(ESlateVisibility::Visible);
		}
	}
}

void UWBP_ConnectionError::DismissError()
{
	if (UGameInstance* GI = GetGameInstance())
	{
		if (USteamLobbySubsystem* LobbySub = GI->GetSubsystem<USteamLobbySubsystem>())
		{
			LobbySub->ClearPendingDisconnectError();
		}
	}
	RemoveFromParent();
}

void UWBP_ConnectionError::HandleOkClicked()
{
	DismissError();
}
