#include "UI/WBP_ChoicePromptBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/PC_PrisonerController.h"
#include "InputCoreTypes.h"

TSharedRef<SWidget> UWBP_ChoicePromptBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_ChoicePromptBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(460.f, 270.f));
	if (!Box)
	{
		return;
	}

	UTextBlock* Header = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Header"), TEXT("DEGERLI BULUNTU!"), 22, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	Header->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Header, 6.f);

	Txt_ItemName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ItemName"), TEXT("Esya"), 18);
	Txt_ItemName->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ItemName, 4.f);

	Txt_ItemValue = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ItemValue"), TEXT("Deger: $0"), 16, FLinearColor(0.5f, 1.f, 0.6f, 1.f));
	Txt_ItemValue->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ItemValue, 8.f);

	Btn_HandOverToGuard = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_HandOverToGuard"), TEXT("[E] Gardiyana Teslim Et (-Suphe)"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_HandOverToGuard, 6.f);

	Btn_StealToStash = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_StealToStash"), TEXT("[F] Gizli Zulaya Cal (+Suphe)"), FLinearColor(0.72f, 0.22f, 0.22f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_StealToStash, 6.f);
}

void UWBP_ChoicePromptBase::NativeConstruct()
{
	Super::NativeConstruct();

	SetIsFocusable(true);

	if (Btn_HandOverToGuard)
	{
		Btn_HandOverToGuard->OnClicked.AddDynamic(this, &UWBP_ChoicePromptBase::HandleHandOverClicked);
	}
	if (Btn_StealToStash)
	{
		Btn_StealToStash->OnClicked.AddDynamic(this, &UWBP_ChoicePromptBase::HandleStealClicked);
	}
}

void UWBP_ChoicePromptBase::NativeDestruct()
{
	if (Btn_HandOverToGuard)
	{
		Btn_HandOverToGuard->OnClicked.RemoveDynamic(this, &UWBP_ChoicePromptBase::HandleHandOverClicked);
	}
	if (Btn_StealToStash)
	{
		Btn_StealToStash->OnClicked.RemoveDynamic(this, &UWBP_ChoicePromptBase::HandleStealClicked);
	}

	Super::NativeDestruct();
}

void UWBP_ChoicePromptBase::InitWithItem(const FInventoryItemData& FoundItem)
{
	PendingItem = FoundItem;

	if (Txt_ItemName)
	{
		const FText NameText = FoundItem.DisplayName.IsEmpty()
			? FText::FromName(FoundItem.ItemId)
			: FoundItem.DisplayName;
		Txt_ItemName->SetText(NameText);
	}

	if (Txt_ItemValue)
	{
		Txt_ItemValue->SetText(FText::FromString(FString::Printf(TEXT("Deger: $%d"), FoundItem.BaseValue)));
	}
}

void UWBP_ChoicePromptBase::ChooseHandOverToGuard()
{
	ResolveChoice(true);
}

void UWBP_ChoicePromptBase::ChooseStealToStash()
{
	ResolveChoice(false);
}

FReply UWBP_ChoicePromptBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey PressedKey = InKeyEvent.GetKey();
	if (PressedKey == EKeys::E)
	{
		ChooseHandOverToGuard();
		return FReply::Handled();
	}
	if (PressedKey == EKeys::F)
	{
		ChooseStealToStash();
		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_ChoicePromptBase::HandleHandOverClicked()
{
	ChooseHandOverToGuard();
}

void UWBP_ChoicePromptBase::HandleStealClicked()
{
	ChooseStealToStash();
}

void UWBP_ChoicePromptBase::ResolveChoice(bool bHandOverToGuard)
{
	if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
	{
		PC->Server_SubmitContrabandChoice(PendingItem, bHandOverToGuard);
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}

	RemoveFromParent();
}
