#include "UI/RYScrapStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/TextBlock.h"
#include "Engine/Texture2D.h"
#include "UI/RYKit.h"

namespace
{
	UTexture2D* ScrapTexture(const TCHAR* Name)
	{
		return LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/UI/Theme/Scrap/T_Scrap_%s.T_Scrap_%s"), Name, Name));
	}
}

namespace RYScrap
{
FString Upper(FString Line)
{
	static const FString Small = TEXT("iıöüşçğ");
	static const FString Capital = TEXT("İIÖÜŞÇĞ");
	for (TCHAR& C : Line)
	{
		int32 At = INDEX_NONE;
		C = Small.FindChar(C, At) ? Capital[At] : FChar::ToUpper(C);
	}
	return Line;
}

	FLinearColor TonePaint(ERYTactileHudTone Tone)
	{
		switch (Tone)
		{
		case ERYTactileHudTone::Good: return Green;
		case ERYTactileHudTone::Warn: return RYStyle::Warn;
		case ERYTactileHudTone::Bad:  return RYStyle::FromSRGB(214, 78, 66);
		default:                      return RYStyle::TextDim;
		}
	}

	FSlateFontInfo TitleFont(int32 Size)
	{
		return FRocketYardUIBuilder::GameFont(FMath::RoundToInt(Size * 0.92f));
	}

	FSlateFontInfo BodyFont(int32 Size)
	{
		return FRocketYardUIBuilder::GameFont(FMath::Max(9, FMath::RoundToInt(Size * 0.78f)));
	}

	FSlateBrush Picture(const TCHAR* Name, float Height, int32 Frame, int32 Frames)
	{
		FSlateBrush Brush;
		UTexture2D* Texture = ScrapTexture(Name);
		Brush.DrawAs = Texture ? ESlateBrushDrawType::Image : ESlateBrushDrawType::NoDrawType;
		Brush.ImageSize = FVector2D(Height, Height);
		if (Texture)
		{
			Brush.SetResourceObject(Texture);
			Brush.ImageSize.X = Height * Texture->GetSizeX() / FMath::Max(1, Texture->GetSizeY() * Frames);
			if (Frames > 1)
			{
				Brush.SetUVRegion(FBox2f(FVector2f(static_cast<float>(Frame) / Frames, 0.f), FVector2f(static_cast<float>(Frame + 1) / Frames, 1.f)));
			}
		}
		return Brush;
	}

	FSlateBrush Card()      { return RYKit::Plate(0.72f); }
	FSlateBrush CardStrip() { return RYKit::Plate(0.6f); }
	FSlateBrush Tape()      { return RYKit::Tape(0.5f); }
	FSlateBrush Paint()     { return FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, 4.f, 0.f); }
	FSlateBrush Groove()    { return FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::TrackFill, RYStyle::WithAlpha(RYStyle::GlassRim, 0.6f), 5.f, 1.f); }

	UTextBlock* Text(UWidgetTree* Tree, FName Name, int32 Size, const FLinearColor& Color, bool bTitle)
	{
		UTextBlock* Txt = Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
		Txt->SetFont(bTitle ? TitleFont(Size) : BodyFont(Size));
		Txt->SetColorAndOpacity(FSlateColor(Color));
		Txt->SetShadowOffset(FVector2D::ZeroVector);
		return Txt;
	}

	UBorder* KeyTag(UWidgetTree* Tree, FName Name, const FString& Key, int32 Size)
	{
		return RYKit::Key(Tree, Name, Key, Size); // G-215: one look for every key
	}

	void LightKeyTag(UBorder* Tag, bool bLit, float Glow)
	{
		if (Tag)
		{
			RYKit::SetKey(Tag, bLit ? ERYKitKey::Lit : ERYKitKey::Plain);
			const float Size = bLit ? 1.02f + 0.07f * Glow : 1.f;
			Tag->SetRenderScale(FVector2D(Size, Size));
		}
	}

	UBorder* PaintedLine(UWidgetTree* Tree, FName Name, int32 Size, UTextBlock** OutText)
	{
		UBorder* Line = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
		Line->SetPadding(FMargin(20.f, 6.f, 22.f, 9.f)); // the plate's own shadow is on the right and below
		Line->SetHorizontalAlignment(HAlign_Center);
		Line->SetVerticalAlignment(VAlign_Center);
		UTextBlock* Txt = Text(Tree, *FString::Printf(TEXT("%s_Txt"), *Name.ToString()), Size, Pen);
		Line->SetContent(Txt);
		PaintLine(Line, ERYTactileHudTone::Neutral);
		if (OutText)
		{
			*OutText = Txt;
		}
		return Line;
	}

	void PaintLine(UBorder* Line, ERYTactileHudTone Tone)
	{
		if (Line)
		{
			FSlateBrush Tin;
			RYKit::Button(Tone == ERYTactileHudTone::Good ? RYStyle::GoodFill : Tone == ERYTactileHudTone::Warn ? RYStyle::Warn : Tone == ERYTactileHudTone::Bad ? RYStyle::BadFill
				: RYStyle::GlassFillHi, Tin, 0.5f);
			Line->SetBrush(Tin);
			Line->SetBrushColor(FLinearColor::White);
			if (UTextBlock* Txt = Cast<UTextBlock>(Line->GetContent()))
			{
				Txt->SetColorAndOpacity(FSlateColor(Tone == ERYTactileHudTone::Warn ? Ink : Pen));
			}
		}
	}
}

void FRYScrapTally::Build(UWidgetTree* Tree, const FString& Name, float Cell, const FLinearColor& Color)
{
	Root = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *Name);
	for (int32 Group = 0; Group < MaxMarks / 5; ++Group)
	{
		UOverlay* Both = Tree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("%s_%d"), *Name, Group));
		if (UHorizontalBoxSlot* S = Root->AddChildToHorizontalBox(Both))
		{
			S->SetPadding(FMargin(0.f, 0.f, Cell * 0.12f, 0.f));
			S->SetVerticalAlignment(VAlign_Center);
		}
		for (int32 Layer = 0; Layer < 2; ++Layer)
		{
			UImage* Img = Tree->ConstructWidget<UImage>(UImage::StaticClass(), *FString::Printf(TEXT("%s_%d_%d"), *Name, Group, Layer));
			Img->SetBrush(RYScrap::Picture(TEXT("Tally"), Cell, 4, 5));
			Img->SetColorAndOpacity(Layer == 0 ? Color.CopyWithNewOpacity(0.2f) : Color);
			Img->SetVisibility(ESlateVisibility::Collapsed);
			Both->AddChildToOverlay(Img);
			(Layer == 0 ? Faint : Marks).Add(Img);
		}
	}
}

bool FRYScrapTally::Set(int32 NewDone, int32 NewOf)
{
	NewOf = FMath::Clamp(NewOf, 0, MaxMarks);
	NewDone = FMath::Clamp(NewDone, 0, NewOf);
	if (!Root || (NewDone == Done && NewOf == Of))
	{
		return false;
	}
	const bool bMore = NewOf == Of && NewDone > Done;
	auto Show = [this](UImage* Img, int32 Count)
	{
		Img->SetVisibility(Count > 0 ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		if (Count > 0)
		{
			Img->SetBrush(RYScrap::Picture(TEXT("Tally"), Img->GetBrush().ImageSize.Y, Count - 1, 5));
		}
	};
	for (int32 Group = 0; Group < Marks.Num(); ++Group)
	{
		Show(Faint[Group], FMath::Clamp(NewOf - Group * 5, 0, 5));
		Show(Marks[Group], FMath::Clamp(NewDone - Group * 5, 0, 5));
	}
	Done = NewDone;
	Of = NewOf;
	return bMore;
}
