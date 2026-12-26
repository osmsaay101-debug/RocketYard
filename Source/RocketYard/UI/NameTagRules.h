// Rocket Yard - G-170: when the name over another player's head is to be seen.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "NameTagRules.generated.h"

/** The one row ("Default") of DT_NameTags */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FNameTagRulesRow : public FTableRowBase
{
	GENERATED_BODY()

	/** From the eye to his head (cm): up to here the name is there in full ... */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|NameTag") float FadeFrom = 1200.f;
	/** ... and from here on there is none */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|NameTag") float GoneAt = 1400.f;
	/** Every so many seconds: is there a wall between? */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|NameTag") float LookEvery = 0.15f;
	/** Seconds for the name to come, and to go when he is out of sight */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|NameTag") float ShowSeconds = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|NameTag") float HideSeconds = 0.1f;
	/** How far over the head bone it stands (cm); more with a bigger head */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|NameTag") float AboveHead = 66.f;
	/** Size of the letters, and the longest name before it is cut */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|NameTag") int32 FontSize = 13;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|NameTag") int32 LongestName = 20;

	static const FNameTagRulesRow& Get();

	/** 1 near .. 0 too far */
	float FadeAt(float Distance) const;
	/** How much of it is there after Dt more seconds */
	float Step(float Alpha, float Wanted, float Dt) const;
	/** "Uzun bir oyuncu adı" as it is, a longer one cut with a … */
	FString Fit(const FString& Name) const;
};
