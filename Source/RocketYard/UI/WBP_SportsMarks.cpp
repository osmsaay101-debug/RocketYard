#include "UI/WBP_SportsMarks.h"

#include "Blueprint/WidgetLayoutLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "Player/CH_Prisoner.h"
#include "Rendering/DrawElements.h"
#include "Sports/COMP_Sports.h"
#include "Sports/SportsScoreboard.h"
#include "UI/RYScrapStyle.h"

TSharedRef<SWidget> UWBP_SportsMarks::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		SetVisibility(ESlateVisibility::HitTestInvisible);
		WidgetTree->RootWidget = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("MarksRoot"));
	}
	return Super::RebuildWidget();
}

int32 UWBP_SportsMarks::NativePaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Culling, FSlateWindowElementList& Out, int32 Layer,
	const FWidgetStyle& Style, bool bParentEnabled) const
{
	Layer = Super::NativePaint(Args, Geometry, Culling, Out, Layer, Style, bParentEnabled);
	APlayerController* PC = GetOwningPlayer();
	const ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Me || !IsValid(Sports))
	{
		return Layer;
	}
	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	auto Write = [&](const FString& Text, const FSlateFontInfo& Font, const FVector2D& Middle, const FLinearColor& Color)
	{
		const FVector2D Size = FVector2D(Measure->Measure(Text, Font));
		for (const bool bShadow : { true, false })
		{
			FSlateDrawElement::MakeText(Out, Layer + (bShadow ? 1 : 2), Geometry.ToPaintGeometry(Size, FSlateLayoutTransform(FVector2D(Middle - Size * 0.5) + (bShadow ? FVector2D(1.5, 2.0) : FVector2D::ZeroVector))),
				Text, Font, ESlateDrawEffect::None, bShadow ? FLinearColor(0.f, 0.f, 0.f, 0.75f * Color.A) : Color);
		}
	};
	auto Arrow = [&](const FVector2D& Tip, double Size, float Thick, const FLinearColor& Color)
	{
		const TArray<FVector2D> Points = { Tip + FVector2D(-Size, -Size * 0.8), Tip, Tip + FVector2D(Size, -Size * 0.8) };
		FSlateDrawElement::MakeLines(Out, Layer + 1, Geometry.ToPaintGeometry(), Points, ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, 0.6f * Color.A), true, Thick + 3.f);
		FSlateDrawElement::MakeLines(Out, Layer + 2, Geometry.ToPaintGeometry(), Points, ESlateDrawEffect::None, Color, true, Thick);
	};
	auto Place = [&](const ACH_Prisoner* Who, FVector2D& OutAt)
	{
		return UWidgetLayoutLibrary::ProjectWorldLocationToWidgetPosition(PC, Who->GetActorLocation() + FVector(0.0, 0.0, 122.0), OutAt, false);
	};

	const float Beat = 0.5f + 0.5f * FMath::Sin(static_cast<float>(GetWorld()->GetTimeSeconds()) * 7.f);
	FVector2D At;
	for (const FRYMate& Mate : Sports->GetMates())
	{
		const ACH_Prisoner* Who = Mate.Who.Get();
		if (!Who || !Who->GetPlayerState() || !Place(Who, At))
		{
			continue;
		}
		const FString Name = Who->GetPlayerState()->GetPlayerName().Left(16);
		if (Mate.bChosen)
		{
			const FLinearColor Color = Mate.bOpen ? RYScrap::FromHex(0x7BE06A) : RYScrap::Orange;
			Arrow(At + FVector2D(0.0, -3.0 * Beat), 15.0, 6.f, Color);
			Write(Name, RYScrap::BodyFont(20), At + FVector2D(0.0, -30.0), RYScrap::Cream);
			Write(!Mate.bOpen ? TEXT("Önü kapalı") : Sports->IsHandPass() ? TEXT("[E] Pas") : TEXT("[Sağ Tık] Pas"), RYScrap::BodyFont(16), At + FVector2D(0.0, -52.0), Color);
		}
		else
		{
			const FLinearColor Color = Mate.bOpen ? RYScrap::FromHex(0x7BE06A, 0.8f) : FLinearColor(0.75f, 0.7f, 0.62f, 0.4f);
			Arrow(At, 9.0, 4.f, Color);
			Write(Name, RYScrap::BodyFont(15), At + FVector2D(0.0, -20.0), FLinearColor(RYScrap::Cream.R, RYScrap::Cream.G, RYScrap::Cream.B, Color.A));
		}
	}

	// In a match: his own team is marked all the time, and who calls for the ball louder
	if (const ASportsScoreboard* Board = ASportsScoreboard::MatchOf(Me))
	{
		for (const FRYMatchPlayer& P : Board->GetMatch().Players)
		{
			const ACH_Prisoner* Who = P.Who ? Cast<ACH_Prisoner>(P.Who->GetPawn()) : nullptr;
			if (!Who || Who == Me || Board->AreOpponents(Me, Who) || !Place(Who, At))
			{
				continue;
			}
			if (Sports->GetMates().Num() == 0)
			{
				Arrow(At, 8.0, 3.5f, P.Team == 0 ? RYScrap::FromHex(0xE0503C, 0.85f) : RYScrap::FromHex(0x5C9CE8, 0.85f));
			}
			if (Who->GetSports()->IsCalling())
			{
				Write(TEXT("PAS VER!"), RYScrap::TitleFont(20), At + FVector2D(0.0, -80.0 - 4.0 * Beat), RYScrap::Yellow);
			}
		}
	}
	return Layer + 3;
}
