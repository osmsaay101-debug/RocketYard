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
	// Red accent: this is the point of no return
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredGlassModal(WidgetTree, FVector2D(503.f, 327.f), RYStyle::Bad);
	if (!Box)
	{
		return;
	}
	UTextBlock* Header = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_Header"), TEXT("ROKET KALKISI"), 20, RYStyle::TextMain);
	Header->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Header, 3.f);

	UTextBlock* Question = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Question"), TEXT("Emin misiniz?"), 19, RYStyle::Warn);
	Question->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Question, 4.f);

	UTextBlock* Warning = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Warning"),
		TEXT("Roket birazdan kalkar. Sandalyesinde oturmayan herkes adada kalir."), 13, RYStyle::TextDim);
	Warning->SetJustification(ETextJustify::Center);
	Warning->SetAutoWrapText(true);
	FRocketYardUIBuilder::AddToVBox(Box, Warning, 10.f);

	Btn_Yes = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, TEXT("Btn_Yes"), TEXT("[E] EVET, KALKIS!"), RYStyle::Bad);
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Yes, 5.f);
	Btn_No = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, TEXT("Btn_No"), TEXT("[ESC] VAZGEC"), RYStyle::TextDim);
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

void UWBP_RocketLaunchConfirm::InitWithRocketSite(ARocketSiteBase* InSite)
{
	Site = InSite;
}
