#include "AI_And_Events/DormMainDoor.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace RYDormDoorLocal
{
	/** The hinge eyes of the building (build_dorm_cellblock_g47.py, front()). */
	const FVector HingeL(892.f, -115.f, 0.f);
	const FVector HingeR(892.f, 115.f, 0.f);
	constexpr float DoorX = 889.f;
	constexpr float DoorHalfWidth = 118.f;

	template <class T>
	T* FindDoorAsset(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<T> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}
}
using namespace RYDormDoorLocal;

ADormMainDoor::ADormMainDoor()
{
	bReplicates = true;
	bAlwaysRelevant = true; // its state decides where everybody can walk
	SetNetUpdateFrequency(5.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // only while a guard is on the way or the leaves move

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	auto MakeMesh = [this](const TCHAR* Name, const FVector& At, const TCHAR* Path)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Root);
		C->SetRelativeLocation(At);
		C->SetCollisionProfileName(TEXT("BlockAll"));
		C->SetCanEverAffectNavigation(false);
		C->SetStaticMesh(FindDoorAsset<UStaticMesh>(Path));
		return C;
	};
	LeafL = MakeMesh(TEXT("LeafL"), HingeL, TEXT("/Game/Art/DormIsland/SM_Dorm_MainDoor_L.SM_Dorm_MainDoor_L"));
	LeafR = MakeMesh(TEXT("LeafR"), HingeR, TEXT("/Game/Art/DormIsland/SM_Dorm_MainDoor_R.SM_Dorm_MainDoor_R"));
	LockMesh = MakeMesh(TEXT("LockMesh"), FVector(HingeL.X, 0.f, 0.f), TEXT("/Game/Art/DormIsland/SM_Dorm_MainDoor_Lock.SM_Dorm_MainDoor_Lock"));
	LockMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	LockMesh->SetVisibility(false);
	LockMesh->SetCullDistance(4000.f);

	Blocker = CreateDefaultSubobject<UBoxComponent>(TEXT("Blocker"));
	Blocker->SetupAttachment(Root);
	Blocker->SetRelativeLocation(FVector(DoorX, 0.f, 133.f));
	Blocker->SetBoxExtent(FVector(4.f, DoorHalfWidth, 133.f));
	Blocker->SetCollisionProfileName(TEXT("BlockAll"));
	Blocker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Blocker->SetCanEverAffectNavigation(false);

	ShutSound = FindDoorAsset<USoundBase>(TEXT("/Game/Audio/Environment/SC_Cell_LockUp.SC_Cell_LockUp"));
	OpenSound = FindDoorAsset<USoundBase>(TEXT("/Game/Audio/Environment/SC_Cell_DoorOpen.SC_Cell_DoorOpen"));
	SoundReach = FindDoorAsset<USoundAttenuation>(TEXT("/Game/Audio/Environment/ATT_Door.ATT_Door"));
}

void ADormMainDoor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADormMainDoor, bLocked);
}

void ADormMainDoor::BeginPlay()
{
	Super::BeginPlay();
	if (AGS_IslandState* GS = HasAuthority() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		GS->OnPhaseChanged.AddUniqueDynamic(this, &ADormMainDoor::HandlePhaseChanged);
		bLocked = GS->CurrentPhase == EDayPhase::Night;
	}
	// Whoever joins now sees it as it is, without the swing
	Open = bLocked ? 0.f : 1.f;
	ApplyLocked();
	PlaceLeaves();
}

void ADormMainDoor::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (AGS_IslandState* GS = HasAuthority() && GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		GS->OnPhaseChanged.RemoveDynamic(this, &ADormMainDoor::HandlePhaseChanged);
	}
	Super::EndPlay(EndPlayReason);
}

void ADormMainDoor::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (NewPhase == EDayPhase::Night)
	{
		SendGuard();
	}
	else
	{
		GuardTimeLeft = -1.f;
		SetLocked(false);
	}
}

void ADormMainDoor::SendGuard()
{
	if (!HasAuthority() || bLocked)
	{
		return;
	}
	const FVector Spot = GetActorTransform().TransformPosition(GuardSpot);
	AAI_GuardPatrol* Best = nullptr;
	double BestSq = TNumericLimits<double>::Max();
	for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It; ++It)
	{
		const double Sq = FVector::DistSquared(It->GetActorLocation(), Spot);
		if (Sq < BestSq && !It->bIsAlerted && It->GetDownPhase() == 0)
		{
			BestSq = Sq;
			Best = *It;
		}
	}
	Guard = Best;
	if (Best)
	{
		Best->DirectToLocation(Spot, 4.f, GetActorTransform().TransformPosition(FVector(DoorX, 0.f, 120.f)));
	}
	GuardTimeLeft = Best ? GuardPatience : 0.f;
	ClearTimeLeft = 4.f;
	NextPushIn = 0.f;
	SetActorTickEnabled(true);
}

bool ADormMainDoor::TickGuard(float DeltaSeconds)
{
	if (!HasAuthority() || GuardTimeLeft < 0.f)
	{
		return false;
	}
	GuardTimeLeft = FMath::Max(0.f, GuardTimeLeft - DeltaSeconds);
	const AAI_GuardPatrol* Who = Guard.Get();
	const FVector Spot = GetActorTransform().TransformPosition(GuardSpot);
	const bool bThere = Who && !Who->bIsAlerted && Who->GetDownPhase() == 0 && FVector::Dist2D(Who->GetActorLocation(), Spot) < GuardReach;
	if (!bThere && GuardTimeLeft > 0.f)
	{
		return true;
	}
	NextPushIn -= DeltaSeconds;
	ClearTimeLeft -= DeltaSeconds;
	if (ClearDoorway() || ClearTimeLeft <= 0.f)
	{
		GuardTimeLeft = -1.f;
		SetLocked(true);
		return false;
	}
	return true;
}

bool ADormMainDoor::ClearDoorway()
{
	bool bClear = true;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const FVector L = GetActorTransform().InverseTransformPosition(It->GetActorLocation());
		if (FMath::Abs(L.X - DoorX) < 45.f && FMath::Abs(L.Y) < DoorHalfWidth + 20.f && L.Z > 0.f && L.Z < 270.f)
		{
			bClear = false;
			if (NextPushIn <= 0.f)
			{
				It->LaunchCharacter(GetActorForwardVector() * (L.X < DoorX ? -320.f : 320.f) + FVector(0.f, 0.f, 90.f), true, true);
			}
		}
	}
	if (NextPushIn <= 0.f)
	{
		NextPushIn = 0.6f;
	}
	return bClear;
}

void ADormMainDoor::SetLocked(bool bNewLocked)
{
	if (!HasAuthority() || bLocked == bNewLocked)
	{
		return;
	}
	bLocked = bNewLocked;
	ForceNetUpdate();
	OnRep_Locked();

	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
		const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!Pawn)
		{
			continue;
		}
		if (AGM_PrisonIsland::IsInsideCellblock(Pawn->GetActorLocation()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(bLocked
				? TEXT("Gardiyan kogusun kapisini kilitledi. Koridorun sonundaki posterin arkasina bak.")
				: TEXT("Sabah oldu, kogusun kapisi acildi.")));
		}
		else if (bLocked)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kogusun kapisi kilitlendi. Iceri ancak arkadaki delikten girilir.")), ENotifySeverity::Warning);
		}
	}
}

void ADormMainDoor::OnRep_Locked()
{
	if (!HasActorBegunPlay())
	{
		return;
	}
	ApplyLocked();
	PlaySound(bLocked ? ShutSound : OpenSound);
	SetActorTickEnabled(true);
}

void ADormMainDoor::ApplyLocked()
{
	// The way is shut at once, also while the leaves still swing; they themselves only stop people when they stand still
	Blocker->SetCollisionEnabled(bLocked ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
}

void ADormMainDoor::PlaceLeaves()
{
	const float Angle = FMath::InterpEaseInOut(0.f, OpenAngle, Open, 2.f);
	LeafL->SetRelativeRotation(FRotator(0.f, -Angle, 0.f));
	LeafR->SetRelativeRotation(FRotator(0.f, Angle, 0.f));
	const bool bStill = Open <= 0.f || Open >= 1.f;
	const ECollisionEnabled::Type Solid = bStill ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
	if (LeafL->GetCollisionEnabled() != Solid)
	{
		LeafL->SetCollisionEnabled(Solid);
		LeafR->SetCollisionEnabled(Solid);
	}
	LockMesh->SetVisibility(bLocked && Open <= 0.f);
}

void ADormMainDoor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const bool bWaiting = TickGuard(DeltaSeconds);
	const float Goal = bLocked ? 0.f : 1.f;
	if (Open != Goal)
	{
		Open = FMath::FInterpConstantTo(Open, Goal, DeltaSeconds, 1.f / FMath::Max(0.1f, SwingSeconds));
		PlaceLeaves();
	}
	else if (!bWaiting)
	{
		SetActorTickEnabled(false);
	}
}

void ADormMainDoor::PlaySound(USoundBase* Sound) const
{
	if (Sound && GetNetMode() != NM_DedicatedServer)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, GetActorTransform().TransformPosition(FVector(DoorX, 0.f, 120.f)), 1.2f, 0.8f, 0.f, SoundReach);
	}
}

void ADormMainDoor::Interact_Implementation(AController* Interactor)
{
	// Only a word to whoever tries: the door itself listens to the phase of the day and to the guard
	if (APC_PrisonerController* PC = HasAuthority() && bLocked ? Cast<APC_PrisonerController>(Interactor) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kapi disaridan zincirli. Sabah acilir.")));
	}
}

FText ADormMainDoor::GetInteractPrompt_Implementation() const
{
	return bLocked ? FText::FromString(TEXT("Kapi Kilitli")) : FText::GetEmpty();
}
