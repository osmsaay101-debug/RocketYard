// Rocket Yard — G-154: the look of everything the player works at with his hands: what a prisoner could have made a sign from. Torn
// cardboard with ink on it, the name on masking tape, news in a dab of paint, keys as stamped metal tags, pieces done as marks scratched
// on the wall. Pictures: Tools/Blender/make_scrap_ui_g154.py -> /Game/UI/Theme/Scrap. The menus and windows keep RYStyle (G-93).

#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Styling/SlateBrush.h"
#include "Tactile/RYTactileStation.h"
#include "RYScrapStyle.generated.h"

class UBorder;
class UHorizontalBox;
class UImage;
class UTextBlock;
class UWidgetTree;

/** Marks scratched in fives: so many done, the rest of them faint */
USTRUCT()
struct FRYScrapTally
{
	GENERATED_BODY()

	/** More than this many pieces are not counted in marks */
	static constexpr int32 MaxMarks = 30;

	UPROPERTY(Transient) TObjectPtr<UHorizontalBox> Root;
	UPROPERTY(Transient) TArray<TObjectPtr<UImage>> Faint;
	UPROPERTY(Transient) TArray<TObjectPtr<UImage>> Marks;
	int32 Done = -1;
	int32 Of = -1;

	/** Cell: how high the marks are */
	void Build(UWidgetTree* Tree, const FString& Name, float Cell, const FLinearColor& Color);
	/** True if a mark came on */
	bool Set(int32 NewDone, int32 NewOf);
};

namespace RYScrap
{
	inline FLinearColor FromHex(uint32 Rgb, float A = 1.f)
	{
		FLinearColor C = FLinearColor::FromSRGBColor(FColor((Rgb >> 16) & 255, (Rgb >> 8) & 255, Rgb & 255));
		C.A = A;
		return C;
	}

	// ink and paint (docs/ART_AND_ANIMATION_BIBLE.md, section 1; the paints that carry pale letters are a shade darker)
	inline const FLinearColor Ink       = FromHex(0x231912);
	inline const FLinearColor InkDim    = FromHex(0x4A3626);
	inline const FLinearColor Cream     = FromHex(0xF6ECD0);
	inline const FLinearColor Yellow    = FromHex(0xE2B82E);
	inline const FLinearColor Orange    = FromHex(0xE8762E);
	inline const FLinearColor Turquoise = FromHex(0x28696A);
	inline const FLinearColor Green     = FromHex(0x2F6B38);
	inline const FLinearColor Red       = FromHex(0xAE2C20);

	/** Capital letters, the Turkish ones too (FString::ToUpper knows only a to z, and makes I of i) */
	ROCKETYARD_API FString Upper(FString Line);

	/** The paint under a line of this tone, and the letters on it */
	ROCKETYARD_API FLinearColor TonePaint(ERYTactileHudTone Tone);
	ROCKETYARD_API FLinearColor ToneLetters(ERYTactileHudTone Tone);

	/** Names and keys: Russo One. Everything else: Barlow Condensed (runs small: give it two sizes more) */
	ROCKETYARD_API FSlateFontInfo TitleFont(int32 Size);
	ROCKETYARD_API FSlateFontInfo BodyFont(int32 Size);

	/** T_Scrap_<Name>, stretched between its borders; Scale: how large the borders are drawn */
	ROCKETYARD_API FSlateBrush Box(const TCHAR* Name, const FMargin& Margin, float Scale = 1.f);
	/** T_Scrap_<Name> as it is, Height high; Frame: one of Frames beside each other */
	ROCKETYARD_API FSlateBrush Picture(const TCHAR* Name, float Height, int32 Frame = 0, int32 Frames = 1);

	ROCKETYARD_API FSlateBrush Card();      // a piece of cardboard
	ROCKETYARD_API FSlateBrush CardStrip(); // one for a single line
	ROCKETYARD_API FSlateBrush Tape();
	ROCKETYARD_API FSlateBrush Paint();     // white: tint it
	ROCKETYARD_API FSlateBrush Groove();    // the empty part of a meter

	ROCKETYARD_API UTextBlock* Text(UWidgetTree* Tree, FName Name, int32 Size, const FLinearColor& Color = Ink, bool bTitle = false);
	/** A key as a metal tag; its text is "<Name>_Txt" */
	ROCKETYARD_API UBorder* KeyTag(UWidgetTree* Tree, FName Name, const FString& Key = FString(), int32 Size = 13);
	/** Lit: this one now (Glow 0..1 makes it beat) */
	ROCKETYARD_API void LightKeyTag(UBorder* Tag, bool bLit, float Glow = 0.f);
	/** A line on a dab of paint; its text is "<Name>_Txt" */
	ROCKETYARD_API UBorder* PaintedLine(UWidgetTree* Tree, FName Name, int32 Size, UTextBlock** OutText = nullptr);
	ROCKETYARD_API void PaintLine(UBorder* Line, ERYTactileHudTone Tone);
}
