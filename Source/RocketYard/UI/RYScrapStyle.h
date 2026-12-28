// Rocket Yard — the signs at everything the player works at with his hands: a plate with the state of it, its name on tape, the news on a
// small painted plate, the keys, and pieces done as marks scratched in fives. G-237: made of the same tin as the windows (RYKit); the marks
// and the guard's stencil eye still are pictures of their own (Tools/Blender/make_scrap_ui_g154.py -> /Game/UI/Theme/Scrap).

#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Styling/SlateBrush.h"
#include "Tactile/RYTactileStation.h"
#include "UI/RocketYardUIBuilder.h"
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

	/** Letters on a plate, and the quieter ones */
	inline const FLinearColor Pen       = RYStyle::TextMain;
	inline const FLinearColor PenDim    = RYStyle::TextDim;
	/** Letters on tape and on yellow tin, outlines */
	inline const FLinearColor Ink       = FromHex(0x141920);
	inline const FLinearColor Cream     = FromHex(0xF6ECD0);
	inline const FLinearColor Yellow    = FromHex(0xE2B82E);
	inline const FLinearColor Orange    = FromHex(0xE8762E);
	inline const FLinearColor Green     = RYStyle::FromSRGB(82, 176, 116); // the good part of a meter

	/** Capital letters, the Turkish ones too (FString::ToUpper knows only a to z, and makes I of i) */
	ROCKETYARD_API FString Upper(FString Line);

	/** The fill of a bar of this tone */
	ROCKETYARD_API FLinearColor TonePaint(ERYTactileHudTone Tone);

	/** The font of every screen: a name, and a line a little smaller */
	ROCKETYARD_API FSlateFontInfo TitleFont(int32 Size);
	ROCKETYARD_API FSlateFontInfo BodyFont(int32 Size);

	/** T_Scrap_<Name> as it is, Height high; Frame: one of Frames beside each other */
	ROCKETYARD_API FSlateBrush Picture(const TCHAR* Name, float Height, int32 Frame = 0, int32 Frames = 1);

	ROCKETYARD_API FSlateBrush Card();      // a plate for several lines
	ROCKETYARD_API FSlateBrush CardStrip(); // one for a single line
	ROCKETYARD_API FSlateBrush Tape();
	ROCKETYARD_API FSlateBrush Paint();     // the fill of a bar: tint it
	ROCKETYARD_API FSlateBrush Groove();    // the empty part of a meter

	ROCKETYARD_API UTextBlock* Text(UWidgetTree* Tree, FName Name, int32 Size, const FLinearColor& Color = Pen, bool bTitle = false);
	/** A key (RYKit::Key); its text is "<Name>_Txt" */
	ROCKETYARD_API UBorder* KeyTag(UWidgetTree* Tree, FName Name, const FString& Key = FString(), int32 Size = 13);
	/** Lit: this one now (Glow 0..1 makes it beat) */
	ROCKETYARD_API void LightKeyTag(UBorder* Tag, bool bLit, float Glow = 0.f);
	/** A line on a small painted plate; its text is "<Name>_Txt" */
	ROCKETYARD_API UBorder* PaintedLine(UWidgetTree* Tree, FName Name, int32 Size, UTextBlock** OutText = nullptr);
	ROCKETYARD_API void PaintLine(UBorder* Line, ERYTactileHudTone Tone);
}
