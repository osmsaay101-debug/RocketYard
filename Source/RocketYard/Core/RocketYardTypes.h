#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "RocketYardTypes.generated.h"

UENUM(BlueprintType)
enum class EDayPhase : uint8
{
	Day					UMETA(DisplayName = "1. Gündüz (Zorunlu Çalışma)"),
	EveningBridgeCheck	UMETA(DisplayName = "2. Akşam Geçişi (Köprü & Dedektör)"),
	Night				UMETA(DisplayName = "3. Gece (Tekneler & Kara Borsa)")
};

/** How important an on-screen notification is; the HUD picks its colour from this (F2-03) */
UENUM(BlueprintType)
enum class ENotifySeverity : uint8
{
	Info		UMETA(DisplayName = "Bilgi"),
	Success		UMETA(DisplayName = "Basari"),
	Warning		UMETA(DisplayName = "Uyari"),
	Danger		UMETA(DisplayName = "Tehlike")
};

UENUM(BlueprintType)
enum class EWorkJobType : uint8
{
	Fishing		UMETA(DisplayName = "Balıkçılık"),
	Mining		UMETA(DisplayName = "Madencilik"),
	Woodcutting	UMETA(DisplayName = "Odunculuk"),
	Farming		UMETA(DisplayName = "Tarım")
};

UENUM(BlueprintType)
enum class EItemCategory : uint8
{
	LegalQuota	UMETA(DisplayName = "Yasal Kota Ürünü"),
	Contraband	UMETA(DisplayName = "Kaçak Buluntu"),
	RocketPart	UMETA(DisplayName = "Roket Parçası"),
	IllegalGear	UMETA(DisplayName = "İllegal Ekipman"),
	ChaosItem	UMETA(DisplayName = "Kaos & İhanet Eşyası")
};

/** The five-part rocket before G-53. Only saves written before then still hold it (URY_SaveGame::Upgrade) */
UENUM(BlueprintType)
enum class ERocketStage : uint8
{
	Stage0_Empty		UMETA(DisplayName = "0. Başlanmadı"),
	Stage1_FrameAndRamp	UMETA(DisplayName = "1. İskelet & Rampa"),
	Stage2_TitaniumHull	UMETA(DisplayName = "2. Titanyum Gövde"),
	Stage3_FuelTanks	UMETA(DisplayName = "3. Yakıt Tankları"),
	Stage4_Engine		UMETA(DisplayName = "4. Motor & İticiler"),
	Stage5_ReadyToLaunch UMETA(DisplayName = "5. Navigasyon Çipi & Ateşleme")
};

USTRUCT(BlueprintType)
struct ROCKETYARD_API FInventoryItemData
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	FName ItemId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	EItemCategory Category = EItemCategory::LegalQuota;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	int32 BaseValue = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	int32 QuotaValue = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	int32 Quantity = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	int32 SlotIndex = -1;

	/** Contraband inside a stuffed fish. Only saves written before G-77 still hold it (UCOMP_PrisonerStash::RestoreFromRecord) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	FName HiddenContrabandId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	FText HiddenContrabandName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	int32 HiddenContrabandValue = 0;

	/** G-156: the cracks of the whole stack together (ACaveOddity::Wear of each piece), they lower the price */
	UPROPERTY()
	int32 Cracks = 0;

	/** G-163: which fish it is (row of DT_SeaCatch), how heavy (0 = nobody has rolled it), and whether it has lain on the scale: only then its name says so */
	UPROPERTY()
	FName Variant = NAME_None;

	UPROPERTY()
	float WeightKg = 0.f;

	UPROPERTY()
	bool bWeighed = false;

	/** What a fish has swallowed is settled when it is caught (FRYSeaCatch::RollGems). Only the server knows */
	UPROPERTY(NotReplicated)
	int32 GemSeed = 0;
};

USTRUCT(BlueprintType)
struct ROCKETYARD_API FResourceQuotaEntry
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Quota")
	FName ResourceId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Quota")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Quota")
	int32 CurrentAmount = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Quota")
	int32 TargetAmount = 20;

	/** G-172: it was full once today and everybody has had his money for it (DT_Economy, QuotaGoodPay) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Quota")
	bool bPaid = false;
};

USTRUCT(BlueprintType)
struct ROCKETYARD_API FDailyQuotaRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FName ResourceId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 BaseTargetAmount = 20;
};

/** G-119: the row "Default" of DT_QuotaDayScaling: how much more the quota asks for as the days go by */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FQuotaDayScalingRow : public FTableRowBase
{
	GENERATED_BODY()

	/** G-289: what the base amounts (they are for one prisoner) are multiplied by for 1, 2, 3 ... prisoners */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DataTable")
	TArray<float> TeamFactors = { 1.f, 1.9f, 2.75f, 3.6f, 4.4f, 5.2f, 5.95f, 6.7f };

	/** What the base amounts are multiplied by on day 1, 2, 3 ... */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DataTable")
	TArray<float> FirstDays = { 1.f, 1.1f, 1.2f, 1.3f, 1.4f };

	/** Added for every day after those */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DataTable")
	float LaterDayStep = 0.1f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DataTable")
	float MaxMultiplier = 2.f;

	/** A team whose tools are at this level on average gets ToolLevelStep more to do, and once more for each level above it */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DataTable")
	float ToolsFromLevel = 2.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DataTable")
	float ToolLevelStep = 0.05f;
};

USTRUCT(BlueprintType)
struct ROCKETYARD_API FNightBoatRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FName BoatId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText BoatDisplayName;

	/** F5-02: relative chance of this row being the night's boat (0 = never). A row with no BoatId is "no boat tonight". */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float SpawnWeight = 1.f;
};

USTRUCT(BlueprintType)
struct ROCKETYARD_API FBlackMarketItemRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FName ItemId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	EItemCategory Category = EItemCategory::RocketPart;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 CoinPrice = 100;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	bool bRequiresSharedVault = false;

	/** G-239: he sells it only to somebody whose tool of this number (UCOMP_PrisonerTools::Pick...) is at the best level; -1 = to everybody */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 NeedsBestTool = -1;

	/** G-292: what it is good for, in one sentence under its picture. [X] in it is shown as his own key */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText Info;
};

/** G-53: one of the rocket's twelve parts. The smuggler sells it, one task of the assembly fits it */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRocketPartRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FName PartId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText DisplayName;

	/** 1..12: three in each stage of the assembly, within a stage in any order. It is also its place on the rocket (ARocketFitSpot) and the
	 *  game it is fitted with (RocketFitRules.h) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 Number = 1;

	/** From the team's vault, at the black market */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 CoinCost = 200;

	/** G-292: as FBlackMarketItemRow::Info */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText Info;
};

USTRUCT(BlueprintType)
struct FWorkDropRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FName WorkType = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FName ItemId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	EItemCategory Category = EItemCategory::LegalQuota;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 BaseValue = 10;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 QuotaValue = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 Quantity = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float DropChance = 1.0f;
};

USTRUCT(BlueprintType)
struct FMineCostRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 LayerNum = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 CellsRequiredToUnlockNext = 12;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 WoodPerCell = 4;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 MetalPerCell = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 TallowPerCell = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 IronOreDropQty = 3;
};
