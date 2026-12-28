#include "UI/RYKit.h"
#include "Blueprint/WidgetTree.h"
#include "Core/RYKeys.h"
#include "Components/Border.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UI/RocketYardUIBuilder.h"

namespace
{
	UBorder* KitWritten(UWidgetTree* Tree, FName Name, const FString& Words, int32 Size, const FSlateBrush& Brush, const FMargin& Padding, float Turn, FName TextName)
	{
		UBorder* Strip = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
		Strip->SetBrush(Brush);
		Strip->SetBrushColor(FLinearColor::White);
		Strip->SetPadding(Padding);
		Strip->SetHorizontalAlignment(HAlign_Center);
		Strip->SetVerticalAlignment(VAlign_Center);
		Strip->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
		Strip->SetRenderTransformAngle(Turn);
		UTextBlock* Txt = FRocketYardUIBuilder::MakeText(Tree, TextName.IsNone() ? FName(*FString::Printf(TEXT("%s_Txt"), *Name.ToString())) : TextName, Words, Size, RYKit::Ink);
		Txt->SetAutoWrapText(false);
		Txt->SetShadowOffset(FVector2D::ZeroVector);
		Txt->SetJustification(ETextJustify::Center);
		Strip->SetContent(Txt);
		return Strip;
	}

	// G-246: the keys that stand on the screen, so that they follow when the player changes one
	struct FDrawnKey
	{
		TWeakObjectPtr<UBorder> Key;
		FString Written;
		FString Shown;
	};
	TArray<FDrawnKey> DrawnKeys;

	void RedrawKeys()
	{
		for (FDrawnKey& Drawn : DrawnKeys)
		{
			UBorder* K = Drawn.Key.Get();
			UTextBlock* Txt = K ? Cast<UTextBlock>(K->GetContent()) : nullptr;
			if (!Txt || Txt->GetText().ToString() != Drawn.Shown)
			{
				continue; // gone, or somebody writes other letters on it
			}
			const bool bLit = Txt->GetColorAndOpacity().GetSpecifiedColor().Equals(RYKit::Ink);
			Drawn.Shown = RYKeys::Shown(Drawn.Written);
			Txt->SetText(FText::FromString(Drawn.Shown));
			RYKit::SetKey(K, bLit ? ERYKitKey::Lit : ERYKitKey::Plain);
		}
	}
}

namespace RYKit
{
	UTexture2D* Texture(const TCHAR* Name)
	{
		return LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/UI/Theme/Kit/T_Kit_%s.T_Kit_%s"), Name, Name));
	}

	FSlateBrush Picture(const TCHAR* Name, const FVector2D& Size)
	{
		FSlateBrush Brush;
		UTexture2D* Tex = Texture(Name);
		Brush.DrawAs = Tex ? ESlateBrushDrawType::Image : ESlateBrushDrawType::NoDrawType;
		Brush.ImageSize = Size;
		if (Tex)
		{
			Brush.SetResourceObject(Tex);
		}
		return Brush;
	}

	FSlateBrush Box(const TCHAR* Name, const FVector2D& Size, const FMargin& Border)
	{
		// Not the texture itself: its corners would be drawn as large as the file is (Tools/UE5/import_ui_kit_g215.py)
		UMaterialInterface* Stretched = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/UI/Theme/Kit/MI_Kit_%s.MI_Kit_%s"), Name, Name));
		if (!Stretched)
		{
			return FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::PanelFill, RYStyle::GlassRim, 10.f, 1.5f);
		}
		FSlateBrush Brush;
		Brush.SetResourceObject(Stretched);
		Brush.ImageSize = Size;
		Brush.DrawAs = ESlateBrushDrawType::Box;
		Brush.Margin = FMargin(Border.Left / Size.X, Border.Top / Size.Y, Border.Right / Size.X, Border.Bottom / Size.Y);
		return Brush;
	}

	FSlateBrush Panel(float Scale)
	{
		return Box(TEXT("Panel"), FVector2D(880.f, 620.f) * Scale, FMargin(112.f * Scale)); // the nails and their rust are not stretched
	}

	FSlateBrush Plate(float Scale)
	{
		return Box(TEXT("Plate"), FVector2D(432.f, 102.f) * Scale, FMargin(24.f * Scale));
	}

	FSlateBrush Blank(float Scale)
	{
		return Box(TEXT("Blank"), FVector2D(312.f, 72.f) * Scale, FMargin(24.f * Scale));
	}

	FSlateBrush Card()
	{
		return Box(TEXT("BtnDark"), FVector2D(312.f, 72.f) * 0.7f, FMargin(24.f * 0.7f));
	}

	bool Button(const FLinearColor& Fill, FSlateBrush& OutBrush, float Scale)
	{
		const TCHAR* Name = Fill.Equals(RYStyle::BtnFill) ? TEXT("BtnNavy") : Fill.Equals(RYStyle::Accent) ? TEXT("BtnOrange") : Fill.Equals(RYStyle::BadFill) ? TEXT("BtnRed")
			: Fill.Equals(RYStyle::GoodFill) ? TEXT("BtnGreen") : Fill.Equals(RYStyle::Warn) ? TEXT("BtnYellow") : Fill.Equals(RYStyle::GlassFillHi) ? TEXT("BtnDark") : nullptr;
		if (!Name || !Texture(Name))
		{
			return false;
		}
		OutBrush = Box(Name, FVector2D(312.f, 72.f) * Scale, FMargin(24.f * Scale));
		return true;
	}

	FSlateBrush Tape(float Scale)
	{
		return Box(TEXT("Tape"), FVector2D(416.f, 76.f) * Scale, FMargin(20.f * Scale, 16.f * Scale));
	}

	UBorder* Key(UWidgetTree* Tree, FName Name, const FString& Letter, int32 Size, bool bAsWritten)
	{
		// The picture's own shadow is under the letter on the right and below: the padding brings the letter to the middle of the key
		UBorder* K = KitWritten(Tree, Name, bAsWritten ? Letter : RYKeys::Shown(Letter), Size, FSlateBrush(), FMargin(Size * 0.95f, Size * 0.68f, Size * 0.95f, Size * 0.66f), 0.f, NAME_None);
		SetKey(K, ERYKitKey::Plain);
		if (!bAsWritten && !Letter.IsEmpty())
		{
			static const FDelegateHandle Follow = RYKeys::OnChanged().AddStatic(&RedrawKeys);
			DrawnKeys.RemoveAllSwap([](const FDrawnKey& Drawn) { return !Drawn.Key.IsValid(); });
			DrawnKeys.Add({ K, Letter, RYKeys::Shown(Letter) });
		}
		return K;
	}

	void SetKey(UBorder* K, ERYKitKey State)
	{
		if (!K)
		{
			return;
		}
		UTextBlock* Txt = Cast<UTextBlock>(K->GetContent());
		const float Scale = Txt ? Txt->GetFont().Size / 26.f : 0.6f;
		const bool bWide = Txt && Txt->GetText().ToString().Len() > 2 && State != ERYKitKey::Off;
		const TCHAR* Name = State == ERYKitKey::Lit ? (bWide ? TEXT("KeyWideLit") : TEXT("KeyLit")) : State == ERYKitKey::Off ? TEXT("KeyOff") : bWide ? TEXT("KeyWide") : TEXT("Key");
		K->SetBrush(Box(Name, FVector2D(bWide ? 170.f : 84.f, 80.f) * Scale, FMargin(26.f * Scale)));
		if (Txt)
		{
			Txt->SetColorAndOpacity(FSlateColor(State == ERYKitKey::Plain ? RYStyle::Warn : Ink));
		}
	}

	UBorder* TapeLine(UWidgetTree* Tree, FName Name, const FString& Words, int32 Size, float Turn, FName TextName)
	{
		return KitWritten(Tree, Name, Words, Size, Tape(), FMargin(Size * 1.9f, Size * 0.75f, Size * 1.9f, Size * 0.85f), Turn, TextName);
	}

	UBorder* PaperTag(UWidgetTree* Tree, FName Name, const FString& Words, int32 Size, bool bString, float Turn)
	{
		const float Scale = Size / (bString ? 22.f : 26.f); // as high as the picture is: its hole stays round
		const FSlateBrush Brush = bString ? Box(TEXT("TagString"), FVector2D(176.f, 72.f) * Scale, FMargin(66.f, 30.f, 20.f, 30.f) * Scale)
			: Box(TEXT("Tag"), FVector2D(234.f, 84.f) * Scale, FMargin(52.f, 36.f, 20.f, 36.f) * Scale);
		return KitWritten(Tree, Name, Words, Size, Brush, (bString ? FMargin(54.f, 18.f, 32.f, 18.f) : FMargin(39.f, 21.f, 25.f, 21.f)) * Scale, Turn, NAME_None);
	}

	void SetRing(UImage* Image, float Share, float Size)
	{
		if (!Image)
		{
			return;
		}
		UMaterialInstanceDynamic* Look = Cast<UMaterialInstanceDynamic>(Image->GetBrush().GetResourceObject());
		if (!Look)
		{
			UMaterialInterface* Drawn = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/Kit/M_UI_KitRing.M_UI_KitRing"));
			if (!Drawn)
			{
				return;
			}
			Look = UMaterialInstanceDynamic::Create(Drawn, Image);
			FSlateBrush Brush;
			Brush.DrawAs = ESlateBrushDrawType::Image;
			Brush.ImageSize = FVector2D(Size, Size);
			Brush.SetResourceObject(Look);
			Image->SetBrush(Brush);
		}
		Look->SetScalarParameterValue(TEXT("Share"), FMath::Clamp(Share, 0.f, 1.f));
	}

	FString Sentence(const FString& Line)
	{
		static const FString Small = TEXT("iıöüşçğ");
		static const FString Capital = TEXT("İIÖÜŞÇĞ");
		int32 At = INDEX_NONE;
		for (const TCHAR C : Line)
		{
			if (FChar::IsLower(C) || Small.FindChar(C, At))
			{
				return Line;
			}
		}
		FString Out = Line;
		bool bFirst = true;
		for (TCHAR& C : Out)
		{
			const bool bLetter = FChar::IsAlpha(C) || Capital.FindChar(C, At);
			if (bLetter && !bFirst)
			{
				C = Capital.FindChar(C, At) ? Small[At] : FChar::ToLower(C);
			}
			bFirst = bFirst && !bLetter;
		}
		return Out;
	}
}
