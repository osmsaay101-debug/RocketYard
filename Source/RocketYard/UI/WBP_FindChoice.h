// G-174: contraband fell out of a felled tree: into the bag, or to the guard? The mouse wheel chooses, one key says yes, and the game goes
// on meanwhile. The strip only tells the server what he chose (APC_PrisonerController::Server_SubmitContrabandChoice).

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RocketYardTypes.h"
#include "WBP_FindChoice.generated.h"

class UBorder;
class UImage;
class UTextBlock;

/** What is on offer and what he has chosen so far; the first one is on the strip */
struct ROCKETYARD_API FRYFindOffers
{
	struct FOffer
	{
		int32 Id = 0;
		FInventoryItemData Item;
		double Since = 0.0;
	};
	TArray<FOffer> Offers;
	bool bHandIn = false;
	/** An answer is on its way until then */
	double SentUntil = 0.0;

	/** The [E] of what he did just before does not answer yet */
	static constexpr double Settle = 0.4;
	static constexpr double Resend = 1.0;

	void Add(int32 Id, const FInventoryItemData& Item, double Now);
	void Remove(int32 Id, double Now);
	/** One notch of the wheel: the other answer. False = nothing on offer */
	bool Scroll(int32 Step);
	/** True = send this answer now */
	bool Confirm(double Now, int32& OutId, bool& bOutHandIn);
};

UCLASS()
class ROCKETYARD_API UWBP_FindChoice : public UUserWidget
{
	GENERATED_BODY()

public:
	void AddOffer(int32 OfferId, const FInventoryItemData& Item);
	void RemoveOffer(int32 OfferId);
	bool IsOpen() const { return State.Offers.Num() > 0; }

	/** True = the strip took it */
	bool Scroll(int32 Step);
	bool Confirm();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void Refresh();

	FRYFindOffers State;
	int32 ShownSeconds = -1;

	UPROPERTY(Transient) TObjectPtr<UBorder> Strip;
	UPROPERTY(Transient) TObjectPtr<UImage> Icon;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Title;
	UPROPERTY(Transient) TObjectPtr<UBorder> KeepLine;
	UPROPERTY(Transient) TObjectPtr<UBorder> HandInLine;
};
