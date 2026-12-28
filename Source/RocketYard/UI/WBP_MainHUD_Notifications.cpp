// HUD_Notifications: notification stack (F2-03) and the work progress ring.
// Messages carry their own severity (ENotifySeverity); the text is never searched for keywords.

#include "UI/WBP_MainHUDInternal.h"
#include "Core/RYKeys.h"
#include "UI/RYScrapStyle.h"

namespace
{
	FLinearColor NoticeAccent(ENotifySeverity Severity)
	{
		switch (Severity)
		{
		case ENotifySeverity::Success: return Col_CashGreen;
		case ENotifySeverity::Warning: return Col_MustardGold;
		case ENotifySeverity::Danger:  return Col_FadedRed;
		default:                       return Col_SoftSilver;
		}
	}
}

void UWBP_MainHUDBase::BuildLayout_Notifications(UCanvasPanel* Canvas)
{
	NoticeStack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("NoticeStack"));
	NoticeStack->SetVisibility(ESlateVisibility::HitTestInvisible);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(NoticeStack))
	{
		S->SetAnchors(FAnchors(0.5f, 0.075f, 0.5f, 0.075f));
		S->SetAlignment(FVector2D(0.5f, 0.f));
		S->SetAutoSize(true);
		S->SetZOrder(30);
	}
	Notices.Empty();
}

void UWBP_MainHUDBase::ShowStatusToast(const FText& Message, float Duration)
{
	ShowNotification(Message, ENotifySeverity::Info, Duration);
}

void UWBP_MainHUDBase::RefreshNoticeLabel(FHudNotice& Notice)
{
	if (Notice.Label)
	{
		Notice.Label->SetText(Notice.Count > 1
			? FText::FromString(FString::Printf(TEXT("%s  \u00D7%d"), *Notice.Text.ToString(), Notice.Count))
			: Notice.Text);
	}
}

void UWBP_MainHUDBase::ShowNotification(const FText& Said, ENotifySeverity Severity, float Duration)
{
	const FText Message = FText::FromString(RYKeys::InText(Said.ToString())); // G-246: with his keys
	if (Message.IsEmptyOrWhitespace() || !NoticeStack || !WidgetTree)
	{
		return;
	}
	// Danger stays a little longer so it is not missed
	const float ShowFor = FMath::Max(Severity == ENotifySeverity::Danger ? 4.f : 2.f, Duration);

	// The same message again: count it instead of stacking a copy
	for (FHudNotice& Existing : Notices)
	{
		if (Existing.Severity == Severity && Existing.Text.EqualTo(Message))
		{
			Existing.Count += 1;
			Existing.Remaining = ShowFor;
			if (Existing.Root)
			{
				Existing.Root->SetRenderOpacity(1.f);
			}
			RefreshNoticeLabel(Existing);
			return;
		}
	}

	while (Notices.Num() >= MaxVisibleNotices)
	{
		RemoveNotice(0);
	}

	const int32 Serial = ++NoticeSerial;
	UBorder* Root = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("Notice_%d"), Serial));
	const FLinearColor Accent = NoticeAccent(Severity);
	Root->SetBrush(RYKit::Plate(0.55f)); // the strip on its left says how bad it is
	Root->SetPadding(FMargin(16.f, 9.f, 22.f, 13.f));

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("NoticeRow_%d"), Serial));
	Root->SetContent(Row);

	UBorder* Pip = FRocketYardUIBuilder::MakeAccentStrip(WidgetTree, *FString::Printf(TEXT("NoticePip_%d"), Serial), Accent, 4.f);
	USizeBox* PipBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("NoticePipBox_%d"), Serial));
	PipBox->SetWidthOverride(4.f);
	PipBox->SetContent(Pip);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(PipBox))
	{
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(0.f, 0.f, 10.f, 0.f));
	}

	USizeBox* TextBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("NoticeTextBox_%d"), Serial));
	TextBox->SetMaxDesiredWidth(560.f);
	UTextBlock* Label = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_Notice_%d"), Serial), Message.ToString(), 15, RYStyle::TextMain);
	TextBox->SetContent(Label);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(TextBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	if (UVerticalBoxSlot* S = NoticeStack->AddChildToVerticalBox(Root))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 5.f));
	}

	if (Severity == ENotifySeverity::Danger && HazardStampRoot && Txt_HazardStamp)
	{
		FString Stamp = RYScrap::Upper(Message.ToString());
		if (Stamp.Len() > 42)
		{
			Stamp = Stamp.Left(40) + TEXT("..");
		}
		Txt_HazardStamp->SetText(FText::FromString(Stamp));
		HazardStampRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
		HazardTimeRemaining = FMath::Max(2.2f, Duration);
	}

	FHudNotice& Notice = Notices.AddDefaulted_GetRef();
	Notice.Text = Message;
	Notice.Severity = Severity;
	Notice.Remaining = ShowFor;
	Notice.Root = Root;
	Notice.Label = Label;
}

void UWBP_MainHUDBase::RemoveNotice(int32 Index)
{
	if (!Notices.IsValidIndex(Index))
	{
		return;
	}
	if (Notices[Index].Root)
	{
		Notices[Index].Root->RemoveFromParent();
	}
	Notices.RemoveAt(Index);
}

void UWBP_MainHUDBase::TickNotifications(float DeltaTime)
{
	for (int32 i = Notices.Num() - 1; i >= 0; --i)
	{
		FHudNotice& Notice = Notices[i];
		Notice.Remaining -= DeltaTime;
		if (Notice.Remaining <= 0.f)
		{
			RemoveNotice(i);
		}
		else if (Notice.Root)
		{
			// Fade out during the last 0.4 s
			Notice.Root->SetRenderOpacity(FMath::Clamp(Notice.Remaining / 0.4f, 0.f, 1.f));
		}
	}
}

void UWBP_MainHUDBase::ShowWorkProgress(const FText& Label, float Fraction)
{
	// "KAYA 3 / 7": three of seven marks beside "KAYA"; anything else is a stroke of paint
	FString Name = Label.ToString();
	int32 Done = 0, Of = 0;
	FString Left, Right;
	if (Name.Split(TEXT("/"), &Left, &Right, ESearchCase::CaseSensitive, ESearchDir::FromEnd) && Right.TrimStartAndEnd().IsNumeric())
	{
		Left.TrimEndInline();
		int32 At = Left.Len();
		while (At > 0 && FChar::IsDigit(Left[At - 1]))
		{
			--At;
		}
		Of = FCString::Atoi(*Right.TrimStart());
		if (At < Left.Len() && Of > 0 && Of <= FRYScrapTally::MaxMarks && (At == 0 || Left[At - 1] == TEXT(' ')))
		{
			Done = FCString::Atoi(*Left.Mid(At));
			Name = Left.Left(At).TrimEnd();
		}
		else
		{
			Of = 0;
		}
	}
	if (Txt_RadialProgressLabel)
	{
		Txt_RadialProgressLabel->SetText(FText::FromString(Name));
	}
	if (WorkTally.Root && WorkBarRoot && WorkFill)
	{
		WorkTally.Root->SetVisibility(Of > 0 ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		WorkBarRoot->SetVisibility(Of > 0 ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
		WorkTally.Set(Done, Of);
		WorkFill->SetRenderScale(FVector2D(FMath::Clamp(Fraction, 0.f, 1.f), 1.f));
	}
	if (RadialProgressRoot)
	{
		RadialProgressRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
		RadialTimeRemaining = 1.9f;
	}
}
