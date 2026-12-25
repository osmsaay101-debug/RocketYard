#include "UI/RYScrapStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/TextBlock.h"
#include "Engine/Font.h"
#include "Engine/FontFace.h"
#include "Engine/Texture2D.h"
#include "Fonts/CompositeFont.h"
#include "UI/RocketYardUIBuilder.h"
#include "UObject/Package.h"

namespace
{
	FSlateFontInfo MakeScrapFont(TWeakObjectPtr<UFont>& Kept, const TCHAR* FacePath, const TCHAR* Name, int32 Size)
	{
		if (!Kept.IsValid())
		{
			UFontFace* Face = LoadObject<UFontFace>(nullptr, FacePath);
			if (!Face)
			{
				return FRocketYardUIBuilder::GameFont(Size);
			}
			UFont* Font = NewObject<UFont>(GetTransientPackage(), FName(Name));
			Font->FontCacheType = EFontCacheType::Runtime;
			FTypefaceEntry Entry(FName(TEXT("Regular")));
			Entry.Font = FFontData(Face);
			Font->GetMutableInternalCompositeFont().DefaultTypeface.Fonts.Add(Entry);
			Font->AddToRoot(); // for the whole run, like the game's own font
			Kept = Font;
		}
		return FSlateFontInfo(Kept.Get(), Size, FName(TEXT("Regular")));
	}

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
		case ERYTactileHudTone::Warn: return Yellow;
		case ERYTactileHudTone::Bad:  return Red;
		default:                      return Turquoise;
		}
	}

	FLinearColor ToneLetters(ERYTactileHudTone Tone)
	{
		return Tone == ERYTactileHudTone::Warn ? Ink : Cream;
	}

	FSlateFontInfo TitleFont(int32 Size)
	{
		static TWeakObjectPtr<UFont> Kept;
		return MakeScrapFont(Kept, TEXT("/Game/UI/Theme/ConceptC/Fonts/FF_RocketYard_Bold.FF_RocketYard_Bold"), TEXT("RYScrapTitleFont"), Size);
	}

	FSlateFontInfo BodyFont(int32 Size)
	{
		static TWeakObjectPtr<UFont> Kept;
		return MakeScrapFont(Kept, TEXT("/Game/UI/Theme/ConceptC/Fonts/FF_RocketYard_Clean.FF_RocketYard_Clean"), TEXT("RYScrapBodyFont"), Size);
	}

	FSlateBrush Box(const TCHAR* Name, const FMargin& Margin, float Scale)
	{
		UTexture2D* Texture = ScrapTexture(Name);
		if (!Texture)
		{
			return FRocketYardUIBuilder::MakeRoundedBrush(FromHex(0xC9A06B), Ink, 3.f, 1.5f); // the pictures are missing: plain card
		}
		FSlateBrush Brush;
		Brush.SetResourceObject(Texture);
		Brush.ImageSize = FVector2D(Texture->GetSizeX(), Texture->GetSizeY()) * Scale;
		Brush.DrawAs = ESlateBrushDrawType::Box;
		Brush.Margin = Margin;
		return Brush;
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

	FSlateBrush Card()      { return Box(TEXT("Card"), FMargin(0.11f, 0.2f), 0.8f); }
	FSlateBrush CardStrip() { return Box(TEXT("Strip"), FMargin(0.08f, 0.42f), 0.8f); }
	FSlateBrush Tape()      { return Box(TEXT("Tape"), FMargin(0.12f, 0.3f), 0.9f); }
	FSlateBrush Paint()     { return Box(TEXT("Paint"), FMargin(0.24f, 0.3f), 0.8f); }
	FSlateBrush Groove()    { return Box(TEXT("Groove"), FMargin(0.06f, 0.4f), 0.8f); }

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
		UBorder* Tag = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
		Tag->SetBrush(Box(TEXT("Key"), FMargin(0.22f, 0.4f), 0.62f));
		Tag->SetPadding(FMargin(11.f, 5.f, 11.f, 4.f)); // the font sits high in its line
		Tag->SetHorizontalAlignment(HAlign_Center);
		Tag->SetVerticalAlignment(VAlign_Center);
		Tag->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
		UTextBlock* Txt = Text(Tree, *FString::Printf(TEXT("%s_Txt"), *Name.ToString()), Size, Ink, true);
		Txt->SetText(FText::FromString(Key));
		Tag->SetContent(Txt);
		LightKeyTag(Tag, false);
		return Tag;
	}

	void LightKeyTag(UBorder* Tag, bool bLit, float Glow)
	{
		if (Tag)
		{
			Tag->SetBrushColor(bLit ? FMath::Lerp(Orange, Yellow, 0.35f * Glow) : Yellow);
			const float Size = bLit ? 1.02f + 0.07f * Glow : 1.f;
			Tag->SetRenderScale(FVector2D(Size, Size));
		}
	}

	UBorder* PaintedLine(UWidgetTree* Tree, FName Name, int32 Size, UTextBlock** OutText)
	{
		UBorder* Line = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
		Line->SetBrush(Paint());
		Line->SetPadding(FMargin(26.f, 3.f, 30.f, 5.f));
		Line->SetHorizontalAlignment(HAlign_Center);
		Line->SetVerticalAlignment(VAlign_Center);
		UTextBlock* Txt = Text(Tree, *FString::Printf(TEXT("%s_Txt"), *Name.ToString()), Size, Cream);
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
			Line->SetBrushColor(TonePaint(Tone));
			if (UTextBlock* Txt = Cast<UTextBlock>(Line->GetContent()))
			{
				Txt->SetColorAndOpacity(FSlateColor(ToneLetters(Tone)));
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
