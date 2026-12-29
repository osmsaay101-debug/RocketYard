// Rocket Yard — G-215: the key that does something, shown on the thing itself instead of a line at the bottom of the screen. Words only
// where he needs them: a price, a count, a reason why not, or which of several keys does what. What is said comes from the prompt lines
// (IInteractableInterface::GetInteractPrompt and the HandsPrompts); this reads them, so no thing has to know about the picture.

#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"

class APlayerController;
class UBorder;
class UCanvasPanel;
class UHorizontalBox;
class UImage;
class USceneComponent;
struct FHitResult;
class UTextBlock;
class UVerticalBox;
class UWidgetTree;

/** One key of a prompt line with what belongs to it */
struct FRYKeyPart
{
	FString Key;    // "E", "Sol Tık"; empty: only words
	FString Words;  // short, as a sentence
	FString Name;   // G-237: of the thing it is about: "KALDIR: ALTIN KLOZET"
	FString Tag;    // on the paper tag: "$50", "3/8", "4 sn"
	FString Note;   // why not, or what to know
	bool bHold = false; // to be held down
	bool bOff = false;  // does nothing now
	bool bPoor = false; // the tag says what he lacks

	bool operator==(const FRYKeyPart& Other) const = default;
};

namespace RYKeyMarks
{
	/** "[E] Topu Al   -   [SOL TIK] Basılı Tut: Şut" as its two keys */
	ROCKETYARD_API TArray<FRYKeyPart> Read(const FString& Line);
	/** G-220: the one place on what this look hits where its key stands: IInteractableInterface::GetKeyPlace, else its middle */
	ROCKETYARD_API FVector PlaceOn(const FHitResult& Hit);
	/** G-237: what the thing is called that this look hits, for those whose prompt line does not say it behind a colon; empty: it does,
	 *  or there is no word for it (RYKeyNames.cpp) */
	ROCKETYARD_API FString NameOf(const FHitResult& Hit, const FString& Line);
}

/** Up to five keys under each other, on a thing or beside the hands; over them the name of the thing */
struct FRYKeyMark
{
	static constexpr int32 MostRows = 5;

	void Build(UWidgetTree* Tree, UCanvasPanel* Canvas, const FString& Name);
	/** Every frame; an empty line hides it. bWords: also a single key says what it does. Progress: the ring round the key that is held.
	 *  Name: what the thing is called; empty: as the line says it */
	void Show(const FString& Line, bool bWords, float Progress, const APlayerController* PC, float DeltaTime, const FString& Name = FString());
	/** The key stands on what this look hits, always at the same place of it */
	void Follow(const FHitResult& Hit);
	/** The key stands there; Thing: moves with it (may be null) */
	void Follow(const AActor* Thing, const FVector& Place);
	/** After Follow: brings the key to that place on the screen */
	void PlaceOnThing(const APlayerController* PC, const FVector2D& Screen);
	/** Its lower left corner, in the canvas */
	void PlaceAt(const FVector2D& LowerLeft, float Scale);

	UHorizontalBox* FirstRow() const { return Rows.Num() > 0 ? Rows[0].Root : nullptr; }
	UVerticalBox* Root = nullptr; // the widgets are kept alive by their tree

private:
	struct FRow
	{
		UHorizontalBox* Root = nullptr;
		class UWidget* Cell = nullptr;
		UBorder* Key = nullptr;
		UImage* Mouse = nullptr;
		UImage* Ring = nullptr;
		UBorder* Tag = nullptr;
		UBorder* Tape = nullptr;
		FKey Pressed;
		bool bDown = false;
	};
	void Write(const FString& Line, bool bWords, const FString& Name);

	UBorder* NamePlate = nullptr;

	TArray<FRow> Rows;
	TArray<FRYKeyPart> Parts;
	FString Shown;
	FString ShownName;
	bool bShownWords = false;
	int32 ShownKeys = 0; // G-246
	bool bHidden = true;
	float Age = 0.f;
	float LastScale = 1.f;

	bool bPlaced = false;
	TWeakObjectPtr<const USceneComponent> On;
	FVector Local = FVector::ZeroVector; // on On; without it in the world
};
