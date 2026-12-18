#include "Tactile/RYTactileTestStation.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

ARYTactileTestStation::ARYTactileTestStation()
{
	bReplicates = true;
	bAlwaysRelevant = true;

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	RootComponent = InteractBox;
	InteractBox->SetBoxExtent(FVector(40.f, 40.f, 40.f));
	InteractBox->SetCollisionProfileName(TEXT("NoCollision"));
	InteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	Target = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Target"));
	Target->SetupAttachment(InteractBox);
	Target->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Target->SetRelativeLocation(FVector(0.f, 0.f, 60.f));
	Target->SetRelativeScale3D(FVector(0.2f));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (Sphere.Succeeded())
	{
		Target->SetStaticMesh(Sphere.Object);
	}
}

void ARYTactileTestStation::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARYTactileTestStation, RepPresses);
}

FVector ARYTactileTestStation::GetAimTarget() const
{
	return Target ? Target->GetComponentLocation() : GetActorLocation();
}

void ARYTactileTestStation::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority())
	{
		return;
	}
	if (URYTactileComponent* T = URYTactileComponent::FindFor(Interactor))
	{
		if (FVector::Dist(T->GetOwner()->GetActorLocation(), GetActorLocation()) <= TactileRange())
		{
			T->ServerBeginSession(this);
		}
	}
}

FText ARYTactileTestStation::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Test Istasyonu"));
}

FText ARYTactileTestStation::TactileHint() const
{
	return FText::FromString(TEXT("[Sol Tik] Vur  [E] Birak"));
}

void ARYTactileTestStation::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	LastAimDistance = Aim.DistanceToRay(GetAimTarget(), 2000.f);
	switch (Action)
	{
	case ERYTactileAction::Press:
		++ServerPresses;
		++RepPresses;
		Multicast_Hit(GetAimTarget());
		break;
	case ERYTactileAction::Release:
		++ServerReleases;
		if (const URYTactileComponent* T = URYTactileComponent::FindFor(PC))
		{
			LastHoldSeconds = T->GetPrimaryPressTime() > 0.0 ? static_cast<float>(GetWorld()->GetTimeSeconds() - T->GetPrimaryPressTime()) : 0.f;
		}
		break;
	case ERYTactileAction::AltPress:
		++ServerAltPresses;
		break;
	default:
		break;
	}
}

void ARYTactileTestStation::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	++ServerEnds;
	LastEndReason = static_cast<uint8>(Reason);
}

void ARYTactileTestStation::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	++LocalBegins;
	if (URYTactileComponent* T = Prisoner ? Prisoner->GetTactileComponent() : nullptr)
	{
		T->LocalShowHeldProp(nullptr, URYTactileFX::PaintMaterial(), FVector(45.f, 16.f, -16.f), FRotator(0.f, 0.f, 0.f), FVector(4.f, 4.f, 18.f));
		T->LocalSetPropJiggle(0.3f);
	}
}

void ARYTactileTestStation::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	++LocalInputs;
	if (Action == ERYTactileAction::Press && Prisoner)
	{
		URYTactileFX::HitStop(Prisoner, 0.06f, 0.2f);
		if (URYTactileComponent* T = Prisoner->GetTactileComponent())
		{
			T->LocalKickProp(0.6f);
		}
	}
}

void ARYTactileTestStation::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	++LocalEnds;
}

void ARYTactileTestStation::Multicast_Hit_Implementation(FVector Loc)
{
	// Every fallback runs here once, so a test sees none of them crash without art
	URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Sparks(10));
	URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Dust());
	URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Steam(4));
	URYTactileFX::Flash(this, Loc, FLinearColor(0.6f, 0.75f, 1.f), 3000.f, 300.f, 0.15f, 0.5f);
	URYTactileFX::Sound(this, nullptr, static_cast<ERYProcSfx>(1 + RepPresses % 12), Loc, 0.6f, 1.f);
}
