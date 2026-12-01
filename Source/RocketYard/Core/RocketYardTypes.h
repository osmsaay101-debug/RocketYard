#pragma once

#include "CoreMinimal.h"
#include "RocketYardTypes.generated.h"

UENUM(BlueprintType)
enum class EDayPhase : uint8
{
	Day				UMETA(DisplayName = "1. Gündüz (Zorunlu Çalışma)"),
	EveningRollCall	UMETA(DisplayName = "2. Akşamüstü (Sayım & Arama)"),
	Night			UMETA(DisplayName = "3. Gece (Korsan & Borsa)"),
	LateNight		UMETA(DisplayName = "4. Gece Geç (Hangar & Kaos)")
};

UENUM(BlueprintType)
enum class EWorkJobType : uint8
{
	Fishing		UMETA(DisplayName = "Balıkçılık"),
	Mining		UMETA(DisplayName = "Madencilik"),
	Woodcutting	UMETA(DisplayName = "Ormancılık"),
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
};
