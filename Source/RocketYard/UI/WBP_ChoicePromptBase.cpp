#include "UI/WBP_ChoicePromptBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Texture2D.h"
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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(480.f, 330.f));
	if (!Box)
	{
		return;
	}

	UTextBlock* Header = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("Txt_Header"),
		TEXT("DEGERLI KACAK BULUNTU!"),
		21, FLinearColor(0.98f, 0.80f, 0.22f, 1.f));
	Header->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Header, 6.f);

	Img_ItemIcon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_ItemIcon"));
	if (UVerticalBoxSlot* IconSlot = Box->AddChildToVerticalBox(Img_ItemIcon))
	{
		IconSlot->SetHorizontalAlignment(HAlign_Center);
		IconSlot->SetPadding(FMargin(0.f, 4.f, 0.f, 6.f));
	}

	Txt_ItemName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ItemName"), TEXT("Esya"), 18, FLinearColor(0.96f, 0.93f, 0.85f, 1.f));
	Txt_ItemName->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ItemName, 2.f);

	Txt_ItemValue = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ItemValue"), TEXT("Kara Borsa Degeri: $0"), 15, FLinearColor(0.42f, 0.94f, 0.56f, 1.f));
	Txt_ItemValue->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ItemValue, 10.f);

	Btn_HandOverToGuard = FRocketYardUIBuilder::MakeButton(
		WidgetTree, TEXT("Btn_HandOverToGuard"),
		TEXT("[E] GARDIYANA TESLIM ET  (-20% SUPHE, +KOTA)"),
		FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_HandOverToGuard, 6.f);

	Btn_StealToStash = FRocketYardUIBuilder::MakeButton(
		WidgetTree, TEXT("Btn_StealToStash"),
		TEXT("[F] GIZLI ZULAYA CAL  (+10% SUPHE, GECE SAT)"),
		FLinearColor(0.76f, 0.20f, 0.18f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_StealToStash, 4.f);
}

void UWBP_ChoicePromptBase::NativeConstruct()
{
	Super::NativeConstruct();
	OpenedAt = FPlatformTime::Seconds();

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

void UWBP_ChoicePromptBase::InitWithOffer(int32 OfferId, const FInventoryItemData& FoundItem)
{
	PendingOfferId = OfferId;
	InitWithItem(FoundItem);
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
		Txt_ItemValue->SetText(FText::FromString(FString::Printf(TEXT("Kara Borsa Degeri: $%d"), FoundItem.BaseValue)));
	}

	if (Img_ItemIcon)
	{
		const FString IdLow = FoundItem.ItemId.ToString().ToLower();
		const TCHAR* IconPath = TEXT("/Game/UI/Theme/ConceptC/T_Icon_GoldWatch.T_Icon_GoldWatch");
		if (IdLow.Contains(TEXT("necklace")))
		{
			IconPath = TEXT("/Game/UI/Theme/ConceptC/T_Icon_GoldNecklace.T_Icon_GoldNecklace");
		}
		else if (IdLow.Contains(TEXT("diamond")))
		{
			IconPath = TEXT("/Game/UI/Theme/ConceptC/T_Icon_Diamond.T_Icon_Diamond");
		}
		else if (IdLow.Contains(TEXT("ruby")))
		{
			IconPath = TEXT("/Game/UI/Theme/ConceptC/T_Icon_Ruby.T_Icon_Ruby");
		}
		if (UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, IconPath))
		{
			FSlateBrush Brush;
			Brush.SetResourceObject(Tex);
			Brush.ImageSize = FVector2D(64.f, 64.f);
			Brush.DrawAs = ESlateBrushDrawType::Image;
			Img_ItemIcon->SetBrush(Brush);
			Img_ItemIcon->SetVisibility(ESlateVisibility::Visible);
		}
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
	// the key that closed the window before this one (a held or double-tapped [E]) must not answer here
	if (InKeyEvent.IsRepeat() || FPlatformTime::Seconds() - OpenedAt < 0.5)
	{
		return FReply::Handled();
	}
	const FKey PressedKey = InKeyEvent.GetKey();
	if (PressedKey == EKeys::Escape)
	{
		CloseWindow(ERYWindowCloseReason::Escape);
		return FReply::Handled();
	}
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
		PC->Server_SubmitContrabandChoice(PendingOfferId, bHandOverToGuard);
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}

	PendingOfferId = 0;
	RemoveFromParent();
}

void UWBP_ChoicePromptBase::CloseWindow(ERYWindowCloseReason Reason)
{
	if (Reason == ERYWindowCloseReason::Timeout)
	{
		// No answer: the server hands the item to the guard itself when the offer runs out
		PendingOfferId = 0;
		RemoveFromParent();
		APC_PrisonerController_K2::ReleaseWindow(GetOwningPlayer(), this);
		return;
	}
	// ESC, shock or knockdown: the safe answer, hand it to the guard now
	ResolveChoice(true);
}
