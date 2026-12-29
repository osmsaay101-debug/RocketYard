#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "RYEconomy.generated.h"

/** G-172, DT_Economy (one row): how long a day is and the pay that belongs to no single thing. The numbers were tuned with
 *  Tools/Tests/economy_g172.py; docs/tasarim/ekonomi_g172.md tells why */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYEconomyRow : public FTableRowBase
{
	GENERATED_BODY()

	/** The phases of a day, in seconds. The table is the one place they are changed (G-288); these stand in where it is not read yet */
	static constexpr float UsualDay = 2160.f;
	static constexpr float UsualEvening = 60.f;
	static constexpr float UsualNight = 840.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float DaySeconds = UsualDay;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float EveningSeconds = UsualEvening;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float NightSeconds = UsualNight;

	/** G-204: the rocket parts' prices stand in the tables for one prisoner; each further one adds this part of them */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float MorePerPrisoner = 0.65f;

	/** A bigger team counts as this many */
	static constexpr int32 MostPrisoners = 8;

	/** A scaled price ends on a multiple of this */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 PriceStep = 5;

	/** Paid to every prisoner at once when one of the quota's goods is full ... */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 QuotaGoodPay = 40;

	/** ... and at nightfall when all of them are */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 QuotaNightPay = 60;

	/** So many of the rocket's stages (three parts each) the smuggler has with him on the first night ... */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 StagesFirstNight = 2;

	/** ... and so many more on each later one */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 StagesMoreEachNight = 1;

	/** G-239: so many rocket parts he sells the whole team in one night */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 PartsPerNight = 3;

	/** G-287: the first night on which boats come, and the black market on every so many-th night from then on */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 FirstBoatNight = 2;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 MarketEveryNights = 2;

	/** G-305: so many pieces more the X-ray proof bag holds */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 XRayBagSlots = 1;

	/** Contraband plants in the corn field, and how long a picked one takes to grow again */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 WeedPlants = 8;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float WeedRegrowSeconds = 1200.f;

	/** 0..1: this part of them is the purple and the golden kind, the rest is green */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float WeedPurpleShare = 0.3f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float WeedGoldShare = 0.1f;

	/** What the mine's scale pays for one stone of the quota, before the cart's bonus (DT_DailyCave) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 CaveStoneCoins = 6;

	/** G-199: what the bait grinder pays for one spoiled fish, from and to */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 GrinderPayLeast = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 GrinderPayMost = 8;

	/** G-174: whatever takes energy (running, jumping, a blow, a cob ...) takes this much of its own number (UCOMP_Stamina::Costs) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float EnergyUse = 1.f;

	/** G-199: a roll between the two */
	int32 RollGrinderPay() const { return FMath::RandRange(FMath::Max(0, GrinderPayLeast), FMath::Max(GrinderPayLeast, GrinderPayMost)); }

	/** The table's row, or the values above */
	static const FRYEconomyRow& Get();

	/** The factor for this many prisoners: 1 + MorePerPrisoner x (Players - 1) */
	float GetTeamFactor(int32 Players) const;

	/** What a price of the tables is for this many prisoners */
	int32 GetTeamPrice(int32 TablePrice, int32 Players) const;

	/** So many of the rocket's stages can be bought on the night of this day (1 = the first) */
	int32 GetStagesOnOffer(int32 Day) const;
};
