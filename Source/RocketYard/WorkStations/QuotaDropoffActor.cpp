#include "WorkStations/QuotaDropoffActor.h"
#include "AI_And_Events/CheckpointWall.h"
#include "Algo/Reverse.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYMatchStats.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/SeaCatch.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/RollingLog.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "Engine/StaticMesh.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace QuotaHeaps
{
	struct FHeap
	{
		const TCHAR* Name;
		FName ItemId;
	};
	const FHeap All[] = { { TEXT("Wood"), TEXT("Wood") }, { TEXT("Stone"), TEXT("Stone") }, { TEXT("Corn"), TEXT("Hay") }, { TEXT("Fish"), TEXT("Fish") } };
	constexpr int32 Steps = 3;
}

AQuotaDropoffActor::AQuotaDropoffActor()
{
	bReplicates = true;

	DropoffMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DropoffMesh"));
	RootComponent = DropoffMesh;

	// G-105: built by Tools/Blender/build_quota_station_g105.py; the heaps have the stand's own origin
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Stand(TEXT("/Game/Art/Props/Gameplay/SM_QuotaStation.SM_QuotaStation"));
	StandMesh = Stand.Object;
	DropoffMesh->SetStaticMesh(StandMesh);
	LampLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("Lamp"));
	LampLight->SetupAttachment(DropoffMesh);
	LampLight->SetRelativeLocation(FVector(34.f, -11.f, 198.f)); // just under the bulb (LAMP in the model's script)
	LampLight->SetIntensityUnits(ELightUnits::Candelas);
	LampLight->SetIntensity(7.f);
	LampLight->SetAttenuationRadius(520.f);
	LampLight->SetLightColor(FLinearColor(1.f, 0.72f, 0.42f));
	LampLight->SetCastShadows(false);
	LampLight->MaxDrawDistance = 6000.f;
	LampLight->MaxDistanceFadeRange = 1500.f;
	for (const QuotaHeaps::FHeap& Heap : QuotaHeaps::All)
	{
		UStaticMeshComponent* Mesh = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Heap%s"), Heap.Name));
		Mesh->SetupAttachment(DropoffMesh);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision); // the bins have it
		Mesh->SetVisibility(false);
		HeapMeshes.Add(Mesh);
		for (int32 Step = 1; Step <= QuotaHeaps::Steps; ++Step)
		{
			const FString Path = FString::Printf(TEXT("/Game/Art/Props/Gameplay/SM_QuotaPile_%s_%d.SM_QuotaPile_%s_%d"), Heap.Name, Step, Heap.Name, Step);
			ConstructorHelpers::FObjectFinder<UStaticMesh> Finder(*Path);
			HeapSteps.Add(Finder.Object);
		}
	}
}

void AQuotaDropoffActor::BeginPlay()
{
	Super::BeginPlay();

	// A map that was saved before G-105 still carries the old crate
	if (StandMesh && DropoffMesh->GetStaticMesh() != StandMesh)
	{
		DropoffMesh->SetMobility(EComponentMobility::Movable);
		DropoffMesh->SetStaticMesh(StandMesh);
		DropoffMesh->EmptyOverrideMaterials();
	}
	// G-174: nobody gets up on its roof, and from there onto the checkpoint; whoever jumps below it feels nothing
	if (StandMesh)
	{
		FBox Over = StandMesh->GetBoundingBox();
		Over.Min.Z = RYCheckpointWall::Under - 400.0; // the stand's floor lies at 400
		Over.Max.Z = RYCheckpointWall::Top - 400.0;
		RYCheckpointWall::Add(this, Over);
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		GetWorldTimerManager().SetTimer(HeapTimer, this, &AQuotaDropoffActor::ShowHeaps, 0.5f, true, 0.1f);
	}
}

void AQuotaDropoffActor::ShowHeaps()
{
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	if (!Island)
	{
		return; // not here yet on a guest's machine
	}
	for (int32 i = 0; i < HeapMeshes.Num(); ++i)
	{
		const FName Id = QuotaHeaps::All[i].ItemId;
		const FResourceQuotaEntry* Quota = Island->DailyQuotas.FindByPredicate([Id](const FResourceQuotaEntry& E) { return E.ResourceId == Id; });
		const int32 Done = Quota ? Quota->CurrentAmount : 0;
		const int32 Step = Done <= 0 ? 0 : Done >= Quota->TargetAmount ? 3 : Done * 2 >= Quota->TargetAmount ? 2 : 1;
		if (Step != ShownSteps[i])
		{
			ShownSteps[i] = Step;
			HeapMeshes[i]->SetStaticMesh(Step > 0 ? HeapSteps[i * QuotaHeaps::Steps + Step - 1] : nullptr);
			HeapMeshes[i]->SetVisibility(Step > 0);
		}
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
	ARollingLog::BreakNear(GetWorld(), GetActorLocation(), 520.0); // G-361: a trunk somebody rolled here
	ACaveOddity::GoodsNear(GetWorld(), GetActorLocation(), 400.f, Brought);
	if (ACaveOddity* Held = ACaveOddity::CarriedBy(Prisoner))
	{
		Brought.Insert(Held, 0);
	}
	if (ACaveOddity* OnBack = ACaveOddity::OnBackOf(Prisoner)) // G-198
	{
		Brought.Insert(OnBack, 0);
	}
	// G-79: a tuktuk that is parked beside the box is unloaded along with it; G-105: from its own place before the building too
	for (TActorIterator<ATuktuk> It(GetWorld()); It; ++It)
	{
		const int32 Before = Brought.Num();
		It->BringTo(this, Brought);
		if (Brought.Num() == Before && FMath::Abs(It->GetSpeed()) <= 60.f && FVector::Dist2D(GetActorLocation(), It->GetActorLocation()) <= TuktukReach)
		{
			TArray<ACaveOddity*> On;
			ACaveOddity::GoodsOn(*It, On);
			Algo::Reverse(On); // the last one put on lies on top
			Brought.Append(On);
		}
	}

	// G-265: the box of the mine cart, on a tuktuk that stands here or on the ground beside the stand. TipOut empties it at once, so it counts once
	bool bSold = false;
	if (ADailyCave* Cave = ADailyCave::Get(GetWorld()))
	{
		ACaveHopper* Hopper = Cave->GetHopper();
		const ATuktuk* Under = Hopper ? Hopper->GetTuktuk() : nullptr;
		if (Hopper && (Under ? Under->IsOnWheels() && FMath::Abs(Under->GetSpeed()) <= 60.f && FVector::Dist2D(GetActorLocation(), Under->GetActorLocation()) <= TuktukReach
			: Hopper->Where() == EHopperPlace::OnFloor && FVector::Dist(GetActorLocation(), Hopper->GetActorLocation()) < 400.0))
		{
			bSold = true;
			Cave->TipOut(Hopper, Prisoner, GetActorLocation()); // says itself what came out
		}
	}

	// G-265: the big finds of the mine that came on the tuktuk are sold
	for (int32 i = Brought.Num() - 1; i >= 0; --i)
	{
		ACaveOddity* Piece = Brought[i];
		ADailyCave* Cave = ADailyCave::Get(GetWorld());
		if (Cave && !Piece->IsGoodsPiece() && !Piece->IsLoot() && !Piece->IsJunk() && !Piece->IsShop() && Cast<ATuktuk>(Piece->GetAttachParentActor()))
		{
			Brought.RemoveAt(i);
			Cave->SellOddity(Piece, Prisoner);
			bSold = true;
		}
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

	if (APS_Prisoner* Player = TotalDelivered > 0 ? RYStats::PlayerOf(Prisoner) : nullptr)
	{
		Player->Stats.Delivered += TotalDelivered; // G-291
	}
	const FString Left = FString::Printf(TEXT("Fazla %d adet yarının kotasına kalıyor."), Rest);
	if (TotalDelivered > 0)
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("%d adet kaynak günlük kotaya teslim edildi! %s"), TotalDelivered, Rest > 0 ? *Left : TEXT(""))), ENotifySeverity::Success);
	}
	else if (Rest > 0)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bugünün kotası bunları artık istemiyor. ") + Left), ENotifySeverity::Info);
	}
	else if (bSold)
	{
		return;
	}
	else if (Brought.ContainsByPredicate([](const ACaveOddity* Piece)
	{
		FInventoryItemData Item;
		return IsValid(Piece) && Piece->AsGoods(Item) && Item.ItemId == FRYSeaCatch::SpoiledId;
	}))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bu balık mundar olmuş, kotaya geçmez. Yenisini tut.")), ENotifySeverity::Warning); // G-163
	}
	else
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kotanın istediği bir kaynak getirmedin (odun, taş, mısır, balık).")), ENotifySeverity::Warning);
	}
}

FText AQuotaDropoffActor::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Günlük Kotayı Teslim Et"));
}
