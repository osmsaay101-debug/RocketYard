#include "WorkStations/QuotaDropoffActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GM_PrisonIsland.h"
#include "WorkStations/Tuktuk.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"

AQuotaDropoffActor::AQuotaDropoffActor()
{
	bReplicates = true;

	DropoffMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DropoffMesh"));
	RootComponent = DropoffMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BinFinder(TEXT("/Game/Art/Props/Gameplay/SM_QuotaBin.SM_QuotaBin"));
	if (BinFinder.Succeeded())
	{
		BinMesh = BinFinder.Object;
		DropoffMesh->SetStaticMesh(BinMesh);
	}
}

void AQuotaDropoffActor::BeginPlay()
{
	Super::BeginPlay();

	// The map instance still carries the grey placeholder cube, centred on its origin and stretched
	const UStaticMesh* Current = DropoffMesh->GetStaticMesh();
	const bool bIsPlaceholder = !Current || Current->GetFName() == FName(TEXT("Cube"));
	if (BinMesh && bIsPlaceholder)
	{
		const float CubeHalfHeight = Current ? DropoffMesh->Bounds.BoxExtent.Z : 0.f;
		DropoffMesh->SetMobility(EComponentMobility::Movable);
		DropoffMesh->SetStaticMesh(BinMesh);
		DropoffMesh->EmptyOverrideMaterials();
		DropoffMesh->SetWorldScale3D(FVector::OneVector);
		DropoffMesh->AddWorldOffset(FVector(0.f, 0.f, -CubeHalfHeight));
	}
}

void AQuotaDropoffActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
	if (!PC || !Stash || !GM)
	{
		return;
	}

	// F4-09: Count each item's QuotaValue (e.g. cave finds worth 2 quota per unit) instead of raw item count.
	TArray<FName> ItemIds;
	TMap<FName, int32> ItemQuotaValues;
	for (const FInventoryItemData& Item : Stash->LegalBasket)
	{
		ItemIds.AddUnique(Item.ItemId);
		const int32 UnitVal = FMath::Max(1, Item.QuotaValue);
		int32& BestVal = ItemQuotaValues.FindOrAdd(Item.ItemId);
		BestVal = FMath::Max(BestVal, UnitVal);
	}

	int32 TotalDelivered = 0;
	for (const FName ItemId : ItemIds)
	{
		const int32 Wanted = GM->GetRemainingQuota(ItemId);
		if (Wanted <= 0)
		{
			continue;
		}
		const int32 UnitQuotaValue = FMath::Max(1, ItemQuotaValues.FindRef(ItemId));
		const int32 MaxUnitsNeeded = FMath::DivideAndRoundUp(Wanted, UnitQuotaValue);
		const int32 TakenUnits = Stash->TakeItem(false, ItemId, MaxUnitsNeeded);
		if (TakenUnits > 0)
		{
			const int32 QuotaPoints = TakenUnits * UnitQuotaValue;
			GM->AddResourceToQuota(ItemId, QuotaPoints);
			TotalDelivered += QuotaPoints;
		}
	}

	// G-79: a tuktuk that is parked beside the box is unloaded along with it
	for (TActorIterator<ATuktuk> It(GetWorld()); It; ++It)
	{
		TotalDelivered += It->DeliverTo(this);
	}

	if (TotalDelivered > 0)
	{
		Stash->ReduceSuspicion(FMath::Min(10.f, TotalDelivered * 0.5f));
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("%d adet kaynak gunluk kotaya teslim edildi!"), TotalDelivered)), ENotifySeverity::Success);
	}
	else
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kotanin istedigi bir kaynak yok (odun, tas, misir, balik) ya da kota doldu.")), ENotifySeverity::Warning);
	}
}

FText AQuotaDropoffActor::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Gunluk Kotayi Teslim Et"));
}
