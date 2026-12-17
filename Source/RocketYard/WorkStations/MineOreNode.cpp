#include "WorkStations/MineOreNode.h"
#include "WorkStations/RYRockChips.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Player/CH_Prisoner.h"
#include "Player/ItemPickupActor.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

AMineOreNode::AMineOreNode()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = false;

	OreMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("OreMesh"));
	OreMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = OreMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> IronNodeMesh(TEXT("/Game/Art/MineElevator/SM_MineOreNode_Iron.SM_MineOreNode_Iron"));
	if (IronNodeMesh.Succeeded())
	{
		OreMesh->SetStaticMesh(IronNodeMesh.Object);
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> HitSfx(TEXT("/Game/Audio/Environment/SFX_Mine_PickHit.SFX_Mine_PickHit"));
	if (HitSfx.Succeeded()) { PickHitSound = HitSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> BreakSfx(TEXT("/Game/Audio/Environment/SFX_Mine_RockBreak.SFX_Mine_RockBreak"));
	if (BreakSfx.Succeeded()) { RockBreakSound = BreakSfx.Object; }
}

void AMineOreNode::BeginPlay()
{
	Super::BeginPlay();
	CurrentHits = MaxHits;
	RefreshVisuals();

	if (HasAuthority())
	{
		if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
		{
			GS->OnPhaseChanged.AddDynamic(this, &AMineOreNode::HandlePhaseChanged);
		}
	}
}

void AMineOreNode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (HasAuthority())
	{
		if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
		{
			GS->OnPhaseChanged.RemoveDynamic(this, &AMineOreNode::HandlePhaseChanged);
		}
	}
	Super::EndPlay(EndPlayReason);
}

void AMineOreNode::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineOreNode, CurrentHits);
	DOREPLIFETIME(AMineOreNode, bIsDepleted);
}

void AMineOreNode::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (HasAuthority() && NewPhase == EDayPhase::Day && bIsDepleted)
	{
		bIsDepleted = false;
		CurrentHits = MaxHits;
		RefreshVisuals();
	}
}

void AMineOreNode::OnRep_NodeState()
{
	RefreshVisuals();
}

void AMineOreNode::RefreshVisuals()
{
	if (!OreMesh)
	{
		return;
	}

	if (bIsDepleted)
	{
		OreMesh->SetVisibility(false, true);
		OreMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	else
	{
		OreMesh->SetVisibility(true, true);
		OreMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		const float Ratio = (MaxHits > 0) ? (static_cast<float>(CurrentHits) / static_cast<float>(MaxHits)) : 1.f;
		const float VisualScale = FMath::Lerp(0.48f, 1.0f, FMath::Clamp(Ratio, 0.f, 1.f));
		OreMesh->SetRelativeScale3D(FVector(VisualScale));
	}
}

void AMineOreNode::ApplyPickaxeHit(ACH_Prisoner* Miner, const FVector& HitLocation)
{
	if (!HasAuthority() || bIsDepleted || !Miner)
	{
		return;
	}

	CurrentHits = FMath::Max(0, CurrentHits - 1);
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController());
	// F5-06 co-op (server): someone else is mining this ore wall too -> one more legal ore at the end
	AController* CoopPartner = nullptr;
	const bool bCoop = URYWorkCoopSubsystem::NoteAndCheck(this, Miner->GetController(), EWorkJobType::Mining, GetActorLocation(),
		URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Mining), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Mining), &CoopPartner);

	if (CurrentHits > 0)
	{
		RefreshVisuals();
		ForceNetUpdate();
		Multicast_PlayHitFX(HitLocation, false);
		if (PC)
		{
			PC->Client_ShowWorkProgress(FText::FromString(FString::Printf(
				TEXT("%s %d / %d"), *OreDisplayName.ToString().ToUpper(), MaxHits - CurrentHits, MaxHits)), MaxHits > 0 ? static_cast<float>(MaxHits - CurrentHits) / MaxHits : 0.f);
		}
		return;
	}

	// 5th hit: shatter and physically drop raw Ore pickup(s) onto the cave floor!
	bIsDepleted = true;
	RefreshVisuals();
	Multicast_PlayHitFX(HitLocation, true);

	if (bIsContrabandOre && PC)
	{
		FInventoryItemData DropData;
		DropData.ItemId = OreItemId;
		DropData.DisplayName = OreDisplayName;
		DropData.Category = EItemCategory::Contraband;
		DropData.BaseValue = OreBaseValue;
		DropData.QuotaValue = 1;
		DropData.Quantity = FMath::Max(1, DropQuantity);
		PC->OfferContrabandFind(DropData, this);
		return;
	}

	if (UWorld* World = GetWorld())
	{
		FInventoryItemData DropData;
		DropData.ItemId = OreItemId;
		DropData.DisplayName = OreDisplayName;
		DropData.Category = bIsContrabandOre ? EItemCategory::Contraband : EItemCategory::LegalQuota;
		DropData.BaseValue = OreBaseValue;
		DropData.QuotaValue = bIsContrabandOre ? 0 : 1;
		DropData.Quantity = FMath::Max(1, DropQuantity);
		if (bCoop && !bIsContrabandOre)
		{
			DropData.Quantity += 1;
		}
		LastDropQuantity = DropData.Quantity;

		const FVector SpawnLoc = GetActorLocation() + FVector(0.f, 0.f, 55.f);
		const FVector TossDir = (Miner->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		const FVector TossVel = TossDir * 130.f + FVector(0.f, 0.f, 160.f);

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (AItemPickupActor* Pickup = World->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), SpawnLoc, FRotator::ZeroRotator, Params))
		{
			Pickup->InitDroppedItem(DropData, bIsContrabandOre, TossVel);
		}
	}

	if (PC)
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
			TEXT("%s kirildi! Yere x%d cevher dustu ([E] ile topla, Tas Ocaginda erit!)"), *OreDisplayName.ToString(), LastDropQuantity)
			+ (bCoop && !bIsContrabandOre ? URYWorkCoopSubsystem::CoopSuffix(1, CoopPartner) : FString())), ENotifySeverity::Success);
	}
}

void AMineOreNode::Multicast_PlayHitFX_Implementation(const FVector& HitLocation, bool bShattered)
{
	if (!GetWorld())
	{
		return;
	}
	LastHitFXTime = GetWorld()->GetTimeSeconds();
	if (PickHitSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, PickHitSound, HitLocation, 1.05f, FMath::FRandRange(0.88f, 1.15f));
	}
	// G-05: chips off the ore where the pick bites, a burst when it breaks
	ARYRockChips::Spawn(this, HitLocation, OreMesh ? OreMesh->GetMaterial(0) : nullptr, bShattered ? 12 : 6);
	if (bShattered && RockBreakSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, RockBreakSound, GetActorLocation(), 1.2f, 0.92f);
	}
}
