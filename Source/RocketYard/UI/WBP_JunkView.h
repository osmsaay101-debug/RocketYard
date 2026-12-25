// Rocket Yard - G-165: what one sees from under giant underpants, out of a diver's helmet, or with a face full of soot: a picture over the
// whole screen, below the HUD. It comes and goes by itself and costs nothing while there is none. UCOMP_SeaJunk owns it.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_JunkView.generated.h"

class UImage;

UCLASS()
class ROCKETYARD_API UWBP_JunkView : public UUserWidget
{
	GENERATED_BODY()

public:
	void Show(bool bUndies, bool bHelmet, bool bSoot);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void BuildLayout();
	/** Kinds of pictures, the lowest first */
	static constexpr int32 NumLayers = 3;

	UPROPERTY(Transient) TArray<TObjectPtr<UImage>> Layers;
	bool Wanted[NumLayers] = { false, false, false };
	/** 0 gone .. 1 there */
	float There[NumLayers] = { 0.f, 0.f, 0.f };
};
