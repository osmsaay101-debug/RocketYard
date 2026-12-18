#include "UI/WBP_RocketLaunchConfirm.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/PC_PrisonerController.h"
#include "Escape/RocketSiteBase.h"
#include "InputCoreTypes.h"

TSharedRef<SWidget> UWBP_RocketLaunchConfirm::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_RocketLaunchConfirm::BuildLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(500.f, 290.f));
	if (!Box)
	{
		return;
	}
	UTextBlock* Header = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Header"), TEXT("ROKET KALKISI"), 22, FLinearColor(0.98f, 0.62f, 0.22f, 1.f));
	Header->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Header, 6.f);

	UTextBlock* Question = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Question"), TEXT("Emin misiniz?"), 20, FLinearColor(0.96f, 0.93f, 0.85f, 1.f));
	Question->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Question, 4.f);

	UTextBlock* Warning = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Warning"),
		TEXT("Roket birazdan kalkar. Koltugunda oturmayan herkes adada kalir."), 14, FLinearColor(0.75f, 0.80f, 0.86f, 1.f));
	Warning->SetJustification(ETextJustify::Center);
	Warning->SetAutoWrapText(true);
	FRocketYardUIBuilder::AddToVBox(Box, Warning, 10.f);

	Btn_Yes = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Yes"), TEXT("[E] EVET, KALKIS!"), FLinearColor(0.70f, 0.24f, 0.14f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Yes, 6.f);
	Btn_No = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_No"), TEXT("[ESC] VAZGEC"), FLinearColor(0.20f, 0.27f, 0.36f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_No, 4.f);
}

void UWBP_RocketLaunchConfirm::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
	if (Btn_Yes)
	{
		Btn_Yes->OnClicked.AddUniqueDynamic(this, &UWBP_RocketLaunchConfirm::HandleYes);
	}
	if (Btn_No)
	{
		Btn_No->OnClicked.AddUniqueDynamic(this, &UWBP_RocketLaunchConfirm::HandleNo);
	}
}

FReply UWBP_RocketLaunchConfirm::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();
	// A held [E] from the console press must not answer the question unread
	if ((Key == EKeys::E || Key == EKeys::Enter) && !InKeyEvent.IsRepeat())
	{
		Confirm();
		return FReply::Handled();
	}
	if (Key == EKeys::Escape)
	{
		Cancel();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_RocketLaunchConfirm::HandleYes()
{
	Confirm();
}

void UWBP_RocketLaunchConfirm::HandleNo()
{
	Cancel();
}

void UWBP_RocketLaunchConfirm::Confirm()
{
	Finish(true);
}

void UWBP_RocketLaunchConfirm::Cancel()
{
	Finish(false);
}

void UWBP_RocketLaunchConfirm::CloseWindow(ERYWindowCloseReason Reason)
{
	// ESC, a shock or a timeout never launches
	Finish(false);
}

void UWBP_RocketLaunchConfirm::Finish(bool bLaunch)
{
	if (bAnswered)
	{
		return;
	}
	bAnswered = true;
	APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>();
	if (bLaunch && PC && Site.IsValid())
	{
		PC->Server_ConfirmRocketLaunch(Site.Get());
	}
	RemoveFromParent();
	APC_PrisonerController_K2::ReleaseWindow(PC, this);
}
