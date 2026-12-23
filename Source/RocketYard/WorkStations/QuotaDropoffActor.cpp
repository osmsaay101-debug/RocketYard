#include "WorkStations/QuotaDropoffActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GM_PrisonIsland.h"
#include "WorkStations/CaveOddity.h"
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

	// G-89: the piece in his hands, and what was put down round the box. A piece counts with its own quota worth (F4-09)
	TArray<ACaveOddity*> Brought;
	ACaveOddity::GoodsNear(GetWorld(), GetActorLocation(), 400.f, Brought);
	if (ACaveOddity* Held = ACaveOddity::CarriedBy(Prisoner))
	{
		Brought.Insert(Held, 0);
	}
	// G-79: a tuktuk that is parked beside the box is unloaded along with it
	for (TActorIterator<ATuktuk> It(GetWorld()); It; ++It)
	{
		It->BringTo(this, Brought);
	}

	// G-80: only what the quota still asks for is taken; the rest stays where it is and counts tomorrow
	int32 TotalDelivered = 0;
	int32 Rest = 0;
	for (ACaveOddity* Piece : Brought)
	{
		TotalDelivered += Piece->DeliverQuota(GM);
		FInventoryItemData Item;
		if (IsValid(Piece) && Piece->AsGoods(Item) && GM->IsQuotaItem(Item.ItemId))
		{
			Rest += FMath::Max(1, Item.Quantity);
		}
	}

	const FString Left = FString::Printf(TEXT("Fazla %d adet yarinin kotasina kaliyor."), Rest);
	if (TotalDelivered > 0)
	{
		Stash->ReduceSuspicion(FMath::Min(10.f, TotalDelivered * 0.5f));
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("%d adet kaynak gunluk kotaya teslim edildi! %s"), TotalDelivered, Rest > 0 ? *Left : TEXT(""))), ENotifySeverity::Success);
	}
	else if (Rest > 0)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bugunun kotasi bunlari artik istemiyor. ") + Left), ENotifySeverity::Info);
	}
	else
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kotanin istedigi bir kaynak getirmedin (odun, tas, misir, balik).")), ENotifySeverity::Warning);
	}
}

FText AQuotaDropoffActor::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Gunluk Kotayi Teslim Et"));
}
