#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "RocketYardTypes.generated.h"

UENUM(BlueprintType)
enum class EDayPhase : uint8
{
	Day					UMETA(DisplayName = "1. Gündüz (12 dk - Zorunlu Çalışma)"),
	EveningBridgeCheck	UMETA(DisplayName = "2. Akşam Geçişi (Köprü & Dedektör)"),
	Night				UMETA(DisplayName = "3. Gece (8 dk - Tekneler & Kara Borsa)")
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

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 PerDayIncrease = 5;
};

USTRUCT(BlueprintType)
struct ROCKETYARD_API FNightBoatRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FName BoatId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText BoatDisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	TMap<FName, int32> ItemBuyPrices;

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
};

/** G-53: one of the rocket's twelve parts. The smuggler sells it, one task of the assembly screen fits it */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRocketPartRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FName PartId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText DisplayName;

	/** 1..12: the parts go on in this order, three in each stage of the assembly screen */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 Number = 1;

	/** From the team's vault, at the black market */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 CoinCost = 200;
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
