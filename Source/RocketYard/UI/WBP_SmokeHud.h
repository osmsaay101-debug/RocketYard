// Rocket Yard - G-174: the small card in the corner while he smokes or sits at a game table: how many cigarettes are left in the pack, and the
// keys that are free there. Standing: lower right, over the quota; at a table: lower left, clear of what is played. UCOMP_Smoking owns it.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYTextCache.h"
#include "WBP_SmokeHud.generated.h"

class UBorder;
class UHorizontalBox;
class UTextBlock;

/** What it says */
struct FRYSmokeHud
{
	struct FLine
	{
		/** Empty: only the words */
		FString Key;
		FString Words;
	};

	bool bAtTable = false;
	/** The number is there: so many are left in the pack, of so many, and whole packs besides */
	bool bCounts = false;
	int32 Left = 0;
	int32 Size = 0;
	int32 More = 0;
	TArray<FLine> Lines;

	void Say(const TCHAR* Key, const TCHAR* Words) { Lines.Add({ FString(Key), FString(Words) }); }
};

UCLASS()
class ROCKETYARD_API UWBP_SmokeHud : public UUserWidget
{
	GENERATED_BODY()

public:
	/** Null: it goes away */
	void Show(const FRYSmokeHud* What);
	/** Tests: "17/20 | Q Fırlat"; empty: it is not there */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString GetWords() const { return Said; }

	static constexpr int32 MaxLines = 3;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;

private:
	void BuildLayout();

	UPROPERTY(Transient) TObjectPtr<UBorder> Card;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBox> CountRow;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> CountText;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> MoreText;
	UPROPERTY(Transient) TArray<TObjectPtr<UHorizontalBox>> Rows;
	UPROPERTY(Transient) TArray<TObjectPtr<UBorder>> Tags;
	UPROPERTY(Transient) TArray<TObjectPtr<UTextBlock>> Words;
	FRYTextCache Texts;
	FString Said;
	/** What it looks like now: -1 not set yet, 0 a strip, 1 a card */
	int32 Look = -1;
	int32 Side = -1;
};
