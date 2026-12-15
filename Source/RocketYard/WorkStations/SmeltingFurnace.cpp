#include "WorkStations/SmeltingFurnace.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

ASmeltingFurnace::ASmeltingFurnace()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	FurnaceMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FurnaceMesh"));
	FurnaceMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = FurnaceMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(TEXT("/Game/Art/MineElevator/SM_MineFurnace.SM_MineFurnace"));
	if (MeshFinder.Succeeded())
	{
		FurnaceMesh->SetStaticMesh(MeshFinder.Object);
	}

	FireLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FireLight"));
	FireLight->SetupAttachment(FurnaceMesh);
	FireLight->SetRelativeLocation(FVector(55.f, 0.f, 115.f));
	FireLight->SetIntensityUnits(ELightUnits::Lumens);
	FireLight->SetIntensity(180.f);
	FireLight->SetAttenuationRadius(420.f);
	FireLight->SetLightColor(FLinearColor(1.0f, 0.46f, 0.12f));
	FireLight->SetCastShadows(false);

	static ConstructorHelpers::FObjectFinder<USoundBase> BellSfx(TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
	if (BellSfx.Succeeded()) { SmeltCompleteSound = BellSfx.Object; }
}

void ASmeltingFurnace::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASmeltingFurnace, QueuedIronOre);
	DOREPLIFETIME(ASmeltingFurnace, ReadyMetalSupports);
	DOREPLIFETIME(ASmeltingFurnace, SmeltProgress);
}

void ASmeltingFurnace::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority() && QueuedIronOre > 0)
	{
		SmeltProgress += DeltaSeconds / FMath::Max(0.5f, SmeltDurationSec);
		if (SmeltProgress >= 1.f)
		{
			SmeltProgress = 0.f;
			QueuedIronOre -= 1;
			ReadyMetalSupports += 1;
			if (SmeltCompleteSound && GetWorld())
			{
				UGameplayStatics::PlaySoundAtLocation(this, SmeltCompleteSound, GetActorLocation() + FVector(0.f, 0.f, 80.f), 1.0f, 1.15f);
			}
		}
	}

	// Subtle warm flickering forge light (never blows out the cave!)
	if (FireLight)
	{
		const float TimeSec = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
		const float Flicker = FMath::Sin(TimeSec * 12.f) * 22.f + FMath::Cos(TimeSec * 19.f) * 14.f;
		const float BaseLumens = (QueuedIronOre > 0) ? 340.f : 170.f;
		FireLight->SetIntensity(FMath::Max(60.f, BaseLumens + Flicker));
	}
}

void ASmeltingFurnace::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!Stash)
	{
		return;
	}

	// 1) If smelted MetalSupports are ready, collect all of them first!
	if (ReadyMetalSupports > 0)
	{
		const int32 Taken = ReadyMetalSupports;
		ReadyMetalSupports = 0;

		FInventoryItemData MetalItem;
		MetalItem.ItemId = FName(TEXT("MetalSupport"));
		MetalItem.DisplayName = FText::FromString(TEXT("Metal Destek"));
		MetalItem.Category = EItemCategory::LegalQuota;
		MetalItem.BaseValue = 55;
		MetalItem.QuotaValue = 0;
		MetalItem.Quantity = Taken;
		Stash->AddLegalItem(MetalItem);

		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Tas Ocagindan +%d METAL DESTEK alindi! (Maden iskeletinde kullan)"), Taken)), ENotifySeverity::Success);
		}
		return;
	}

	// 2) Otherwise consume 1 IronOre from LegalBasket and queue smelting
	bool bConsumedOre = false;
	for (int32 i = 0; i < Stash->LegalBasket.Num(); ++i)
	{
		if (Stash->LegalBasket[i].ItemId == FName(TEXT("IronOre")) && Stash->LegalBasket[i].Quantity > 0)
		{
			Stash->LegalBasket[i].Quantity -= 1;
			if (Stash->LegalBasket[i].Quantity <= 0)
			{
				Stash->LegalBasket.RemoveAt(i);
			}
			bConsumedOre = true;
			break;
		}
	}

	if (bConsumedOre)
	{
		QueuedIronOre += 1;
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Demir Cevheri Tas Ocagina atildi! (Eritiliyor... Kuyruk: %d)"), QueuedIronOre)));
		}
	}
	else if (PC)
	{
		if (QueuedIronOre > 0)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Demir eritiliyor (%%%d)... Hazir olunca [E] ile al!"), FMath::RoundToInt(SmeltProgress * 100.f))));
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Eritmek icin DEMIR CEVHERI lazim! Magara 2. odadan demir kaz.")), ENotifySeverity::Warning);
		}
	}
}

FText ASmeltingFurnace::GetInteractPrompt_Implementation() const
{
	if (ReadyMetalSupports > 0)
	{
		return FText::FromString(FString::Printf(TEXT("[E] Metal Destek Al (%d Hazir)"), ReadyMetalSupports));
	}
	if (QueuedIronOre > 0)
	{
		return FText::FromString(FString::Printf(TEXT("[E] Demir Ekle (Eritiliyor: %%%d | Kuyruk: %d)"), FMath::RoundToInt(SmeltProgress * 100.f), QueuedIronOre));
	}
	return FText::FromString(TEXT("[E] Tas Ocagi: Demir Cevheri Erit (1 Demir -> 1 Metal Destek)"));
}
