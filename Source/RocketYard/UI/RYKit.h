// Rocket Yard — G-215: the pieces of the windows and of the interaction keys: tin plates, keys, paper tags, tape, the canvas bag, the table of
// the traders, the sign post of the menu. Pictures: Tools/Blender/make_ui_kit_g215.py -> /Game/UI/Theme/Kit. The colours are those of RYStyle.
// G-237: everything that has a background is made of these: the game screen (money, tools, quota, notices) and the signs at the work too.

#pragma once

#include "CoreMinimal.h"
#include "Styling/SlateBrush.h"

class UBorder;
class UImage;
class UTextBlock;
class UTexture2D;
class UWidgetTree;

enum class ERYKitKey : uint8 { Plain, Lit, Off };

namespace RYKit
{
	inline const FLinearColor Ink      = FLinearColor::FromSRGBColor(FColor(20, 25, 32));   // on paper, tape and yellow tin
	inline const FLinearColor InkGood  = FLinearColor::FromSRGBColor(FColor(38, 98, 52));   // a price
	inline const FLinearColor InkBad   = FLinearColor::FromSRGBColor(FColor(168, 38, 30));

	/** T_Kit_<Name>; null when the pictures are missing */
	ROCKETYARD_API UTexture2D* Texture(const TCHAR* Name);
	/** The whole picture, Size large */
	ROCKETYARD_API FSlateBrush Picture(const TCHAR* Name, const FVector2D& Size);
	/** Stretched between its borders. Size: the picture as large as it is drawn, Border: how much of that is border */
	ROCKETYARD_API FSlateBrush Box(const TCHAR* Name, const FVector2D& Size, const FMargin& Border);

	/** A window: a painted sheet, a little rusty, nailed on planks (G-247). Scale: the size of its corners and nails */
	ROCKETYARD_API FSlateBrush Panel(float Scale = 0.6f);
	/** A small plate on the game screen: the window's tin without its screws */
	ROCKETYARD_API FSlateBrush Plate(float Scale = 0.6f);
	/** The same tin unpainted, pale: tint it */
	ROCKETYARD_API FSlateBrush Blank(float Scale = 0.5f);
	/** A row or a card on a window */
	ROCKETYARD_API FSlateBrush Card();
	/** The tin that belongs to a button colour of RYStyle; false for any other colour */
	ROCKETYARD_API bool Button(const FLinearColor& Fill, FSlateBrush& OutBrush, float Scale = 0.75f);
	ROCKETYARD_API FSlateBrush Tape(float Scale = 0.75f);

	/** A key; its text is "<Name>_Txt". Size: the letter. G-246: it shows the player's own key for that letter, also after he changes it; bAsWritten: the letter itself */
	ROCKETYARD_API UBorder* Key(UWidgetTree* Tree, FName Name, const FString& Letter, int32 Size = 14, bool bAsWritten = false);
	ROCKETYARD_API void SetKey(UBorder* Key, ERYKitKey State);
	/** Words on a strip of tape; its text is "<Name>_Txt" */
	ROCKETYARD_API UBorder* TapeLine(UWidgetTree* Tree, FName Name, const FString& Words, int32 Size = 14, float Turn = 0.f, FName TextName = NAME_None);
	/** Words on a paper tag, "<Name>_Txt"; String: it hangs on a string */
	ROCKETYARD_API UBorder* PaperTag(UWidgetTree* Tree, FName Name, const FString& Words, int32 Size, bool bString, float Turn = 0.f);

	/** The ring round a key that is held, 0..1. G-243: every frame, it fills without steps (M_UI_KitRing) */
	ROCKETYARD_API void SetRing(UImage* Image, float Share, float Size);

	/** A line all in capitals as a sentence, also in Turkish; a line that has small letters stays */
	ROCKETYARD_API FString Sentence(const FString& Line);
}
