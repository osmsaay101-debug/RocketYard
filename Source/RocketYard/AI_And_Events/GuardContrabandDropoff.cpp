#include "AI_And_Events/GuardContrabandDropoff.h"
#include "AI_And_Events/GuardRules.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Seconds after the hand is on it: the flap is up, starts to fall, hits the frame, lies still
	constexpr float FlapUp = 0.22f, FlapFalls = 0.95f, FlapHits = 1.17f, FlapRests = 1.42f;
	constexpr float FlapOpenAngle = 104.f, FlapBounceAngle = 13.f;
}

AGuardContrabandDropoff::AGuardContrabandDropoff()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // only while the flap moves

	BoxMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BoxMesh"));
	BoxMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = BoxMesh;

	FlapMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FlapMesh"));
	FlapMesh->SetupAttachment(BoxMesh);
	FlapMesh->SetRelativeLocation(FVector(2.f, 0.f, 125.f));
	FlapMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision); // the box's own collision reaches over it

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(TEXT("/Game/Art/Security/SM_GuardDropoffBox.SM_GuardDropoffBox"));
	if (MeshFinder.Succeeded()) { BoxMesh->SetStaticMesh(MeshFinder.Object); }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> FlapFinder(TEXT("/Game/Art/Security/SM_GuardDropoffFlap.SM_GuardDropoffFlap"));
	if (FlapFinder.Succeeded()) { FlapMesh->SetStaticMesh(FlapFinder.Object); }

	static ConstructorHelpers::FObjectFinder<USoundBase> FlapSfxFinder(TEXT("/Game/Audio/Environment/SFX_Cell_LockUp_01.SFX_Cell_LockUp_01"));
	if (FlapSfxFinder.Succeeded()) { FlapSound = FlapSfxFinder.Object; }

	static ConstructorHelpers::FObjectFinder<USoundAttenuation> HeardFinder(TEXT("/Game/Audio/Environment/ATT_Door.ATT_Door"));
	HeardFrom = HeardFinder.Object;

	static ConstructorHelpers::FObjectFinder<USoundBase> SfxFinder(TEXT("/Game/Audio/Environment/SFX_Fish_Catch.SFX_Fish_Catch"));
	if (SfxFinder.Succeeded()) { DropoffSound = SfxFinder.Object; }
}

float AGuardContrabandDropoff::GetFlapAngle(float Seconds)
{
	if (Seconds <= 0.f || Seconds >= FlapRests)
	{
		return 0.f;
	}
	if (Seconds < FlapUp)
	{
		return FlapOpenAngle * (1.f - FMath::Square(1.f - Seconds / FlapUp));
	}
	if (Seconds < FlapFalls)
	{
		return FlapOpenAngle;
	}
	if (Seconds < FlapHits)
	{
		return FlapOpenAngle * (1.f - FMath::Square((Seconds - FlapFalls) / (FlapHits - FlapFalls)));
	}
	return FlapBounceAngle * FMath::Sin(PI * (Seconds - FlapHits) / (FlapRests - FlapHits));
}

void AGuardContrabandDropoff::Multicast_PlayDrop_Implementation()
{
	// Pulled again while it is still up: it stays up for the next piece. Falling, it is caught where it is
	if (FlapTime > 0.f && FlapTime < FlapHits)
	{
		const float Up = GetFlapAngle(FlapTime) / FlapOpenAngle;
		FlapTime = FlapTime < FlapUp ? FlapTime : FlapUp * (1.f - FMath::Sqrt(FMath::Max(0.f, 1.f - Up)));
	}
	else
	{
		FlapTime = 0.f;
	}
	SetActorTickEnabled(true);
	if (DropoffSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, DropoffSound, GetActorLocation(), 0.9f, 1.15f, 0.f, HeardFrom);
	}
}

void AGuardContrabandDropoff::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const float Before = FlapTime;
	FlapTime += DeltaSeconds;
	if (Before < FlapHits && FlapTime >= FlapHits && FlapSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, FlapSound, FlapMesh->GetComponentLocation(), 0.45f, 1.5f, 0.f, HeardFrom);
	}
	FlapMesh->SetRelativeRotation(FRotator(GetFlapAngle(FlapTime), 0.f, 0.f));
	if (FlapTime >= FlapRests)
	{
		FlapTime = 0.f;
		SetActorTickEnabled(false);
	}
}

void AGuardContrabandDropoff::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!Stash)
	{
		return;
	}

	if (Stash->SecretStash.Num() == 0)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Teslim edilecek kacak esyan yok.")), ENotifySeverity::Warning);
		}
		return;
	}

	// Surrender 1 contraband item from SecretStash -> less suspicion + quota credit
	FInventoryItemData Item = Stash->SecretStash[0];
	if (Item.Quantity > 1)
	{
		Stash->SecretStash[0].Quantity -= 1;
	}
	else
	{
		Stash->SecretStash.RemoveAt(0);
	}

	const float Relief = FGuardRulesRow::Get().BoxRelief;
	Stash->ReduceSuspicion(Relief);
	if (AGM_PrisonIsland* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr)
	{
		GM->AddResourceToQuota(Item.ItemId, FMath::Max(1, Item.QuotaValue));
	}

	Multicast_PlayDrop();

	if (PC)
	{
		const FString Label = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
			TEXT("Gardiyan kutusuna teslim edildi: %s (-%%%.0f suphe, +Kota)"), *Label, Relief)), ENotifySeverity::Success);
	}
}

FText AGuardContrabandDropoff::GetInteractPrompt_Implementation() const
{
	return FText::FromString(FString::Printf(TEXT("[E] Kacak Esyayi Teslim Et (-%%%.0f Suphe)"), FGuardRulesRow::Get().BoxRelief));
}
