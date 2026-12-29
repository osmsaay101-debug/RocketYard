#include "Activities/ArmWrestleTable.h"
#include "Core/RYUseKeys.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Animation/RYRagdoll.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYMatchStats.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "EngineUtils.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr double JoinCooldown = 1.0;  // one join per controller per second
	constexpr double CalmPress = 0.5;     // G-153: another round costs money: a press left over from the hammering does not ask for it
	constexpr float GuardRange = 2500.f;  // the guard comes from this far, prisoners this near hear of it

	const TCHAR* SideName(int32 Side)
	{
		return Side == 0 ? TEXT("A") : TEXT("B");
	}

	FString NameOf(const ACH_Prisoner* Prisoner)
	{
		if (Prisoner && Prisoner->GetPlayerState())
		{
			const FString Name = Prisoner->GetPlayerState()->GetPlayerName();
			if (!Name.IsEmpty())
			{
				return Name;
			}
		}
		return TEXT("Rakip");
	}

	UStaticMeshComponent* MakePart(AActor* Owner, USceneComponent* Parent, const FName Name, UStaticMesh* Mesh, bool bBlocks)
	{
		UStaticMeshComponent* M = Owner->CreateDefaultSubobject<UStaticMeshComponent>(Name);
		M->SetupAttachment(Parent);
		if (Mesh)
		{
			M->SetStaticMesh(Mesh);
		}
		if (bBlocks)
		{
			M->SetCollisionProfileName(TEXT("BlockAll"));
		}
		else
		{
			M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			M->SetCanEverAffectNavigation(false);
		}
		return M;
	}

	/** G-32: where things stand on side A (table space, x and y, cm); side B is turned by 180 degrees. The arm meshes and the
	 *  sitting clip are modelled for these places (Tools/Blender/build_arm_wrestle_arms_g32.py) */
	const FVector2D PadSpot(-27.f, 5.f);
	const FVector2D PegSpot(-25.f, -26.f);
	const FVector2D StakeSpot(-8.f, 1.f);
	constexpr float ElbowLift = 8.4f; // the elbow joints above the table top: the arms turn about the line between them

	const FName ArmBoneName(TEXT("Arm"));
	const FName ForeArmBoneName(TEXT("ForeArm"));
	const FName HandBoneName(TEXT("Hand"));
}

AArmWrestleTable::AArmWrestleTable()
{
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// G-32: a wooden cable drum on its side face, two small drums as stools, pads, pegs and the bet
	// (Tools/Blender/build_arm_wrestle_g32.py, Tools/UE5/import_arm_wrestle_g32.py)
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SpoolFinder(TEXT("/Game/Art/Props/ArmWrestle/SM_ArmW_SpoolTable.SM_ArmW_SpoolTable"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> StoolFinder(TEXT("/Game/Art/Props/ArmWrestle/SM_ArmW_Stool.SM_ArmW_Stool"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PadFinder(TEXT("/Game/Art/Props/ArmWrestle/SM_ArmW_ElbowPad.SM_ArmW_ElbowPad"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PegFinder(TEXT("/Game/Art/Props/ArmWrestle/SM_ArmW_Peg.SM_ArmW_Peg"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> StakeFinder(TEXT("/Game/Art/Props/ArmWrestle/SM_ArmW_Stake.SM_ArmW_Stake"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> CushionAFinder(TEXT("/Game/Art/Props/ArmWrestle/MI_ArmW_Stool.MI_ArmW_Stool"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> CushionBFinder(TEXT("/Game/Art/Props/ArmWrestle/MI_ArmW_Stool_Orange.MI_ArmW_Stool_Orange"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> PadAFinder(TEXT("/Game/Art/Props/ArmWrestle/MI_ArmW_ElbowPad.MI_ArmW_ElbowPad"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> PadBFinder(TEXT("/Game/Art/Props/ArmWrestle/MI_ArmW_ElbowPad_Orange.MI_ArmW_ElbowPad_Orange"));
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> ClaspFinder(TEXT("/Game/Art/Characters/Rigged/SK_ArmW_Clasp.SK_ArmW_Clasp"));
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> OpenFinder(TEXT("/Game/Art/Characters/Rigged/SK_ArmW_Open.SK_ArmW_Open"));
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> GripFinder(TEXT("/Game/Art/Characters/Rigged/SK_ArmW_Grip.SK_ArmW_Grip"));
	SpoolMesh = SpoolFinder.Object;
	StoolMesh = StoolFinder.Object;
	ElbowPadMesh = PadFinder.Object;
	GripPegMesh = PegFinder.Object;
	StakeMesh = StakeFinder.Object;
	StoolMaterials = { CushionAFinder.Object, CushionBFinder.Object };
	PadMaterials = { PadAFinder.Object, PadBFinder.Object };
	ClaspArmMesh = ClaspFinder.Object;
	OpenArmMesh = OpenFinder.Object;
	GripArmMesh = GripFinder.Object;

	TableMesh = MakePart(this, RootComponent, TEXT("TableMesh"), SpoolMesh, true);
	for (int32 s = 0; s < 2; ++s)
	{
		// the stools never block a walking body (a player gets up beside one, others walk around the table); they
		// still stop traces and props
		UStaticMeshComponent* Stool = MakePart(this, RootComponent, *FString::Printf(TEXT("StoolSeat%s"), SideName(s)), StoolMesh, true);
		Stool->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
		Stool->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		Stool->SetCanEverAffectNavigation(false);
		StoolSeats.Add(Stool);
		USceneComponent* Anchor = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("Seat%s"), SideName(s)));
		Anchor->SetupAttachment(RootComponent);
		SeatAnchors.Add(Anchor);
		ElbowPads.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("ElbowPad%s"), SideName(s)), ElbowPadMesh, false));
		GripPegs.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("GripPeg%s"), SideName(s)), GripPegMesh, false));
		StakePiles.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("Stake%s"), SideName(s)), StakeMesh, false));
		StakePiles[s]->SetVisibility(false);
	}

	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(0.f, 0.f, 72.f), FVector(110.f, 55.f, 65.f));

	Contestants.Init(nullptr, 2);
	ApplyPlatformLayout();

	// G-19: the gameplay tick keeps the default group; the cosmetics run in their own late tick (VisualTick, from
	// BeginPlay on machines that draw). The real table top never moves (its BlockAll collision stays put): a drawn
	// copy bounces on a slam.
	VisualTick.bCanEverTick = true;
	VisualTick.bStartWithTickEnabled = true;
	VisualTick.TickGroup = TG_PostUpdateWork;

	// G-19: default sounds from the project's own library (any slot may be cleared: a procedural sound plays instead)
	static ConstructorHelpers::FObjectFinder<USoundBase> SlapFinder(TEXT("/Game/Audio/Environment/SC_Mole_Whack.SC_Mole_Whack"));
	static ConstructorHelpers::FObjectFinder<USoundBase> ThudFinder(TEXT("/Game/Audio/Player/SFX_Player_LandHard.SFX_Player_LandHard"));
	static ConstructorHelpers::FObjectFinder<USoundBase> CreakFinder(TEXT("/Game/Audio/Player/Footsteps/SFX_Step_Wood_02.SFX_Step_Wood_02"));
	static ConstructorHelpers::FObjectFinder<USoundBase> KnockFinder(TEXT("/Game/Audio/Player/Footsteps/SFX_Step_Wood_04.SFX_Step_Wood_04"));
	static ConstructorHelpers::FObjectFinder<USoundBase> GoFinder(TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
	static ConstructorHelpers::FObjectFinder<USoundBase> CrackFinder(TEXT("/Game/Audio/Environment/SC_Wood_Chop.SC_Wood_Chop"));
	static ConstructorHelpers::FObjectFinder<USoundBase> BreathFinder(TEXT("/Game/Audio/Player/SFX_Player_ExhaustedBreath.SFX_Player_ExhaustedBreath"));
	static ConstructorHelpers::FObjectFinder<USoundBase> HornFinder(TEXT("/Game/Audio/Radio/SFX_Prop_RustyAirhorn.SFX_Prop_RustyAirhorn"));
	SlamSound = SlapFinder.Object;
	LockSound = SlapFinder.Object;
	SlamThudSound = ThudFinder.Object;
	PressSound = CreakFinder.Object;
	CountdownSound = KnockFinder.Object;
	GoSound = GoFinder.Object;
	CounterSound = CrackFinder.Object;
	CrampSound = BreathFinder.Object;
	StrainSound = BreathFinder.Object; // the effort breath (throttled: StrainThrottle)
	WinSound = HornFinder.Object;
}

void FArmWrestleVisualTick::ExecuteTick(float DeltaTime, ELevelTick TickType, ENamedThreads::Type CurrentThread, const FGraphEventRef& MyCompletionGraphEvent)
{
	if (IsValid(Table) && TickType != LEVELTICK_ViewportsOnly)
	{
		Table->UpdateArmVisuals(DeltaTime);
	}
}

void AArmWrestleTable::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// a table that goes away mid-match (destroyed, no longer relevant) leaves nothing behind: no leaning body, no
	// hidden arm, no stowed tools or running feel layer on the local player's view
	if (VisualTick.IsTickFunctionRegistered())
	{
		VisualTick.UnRegisterTickFunction();
	}
	for (int32 s = 0; s < 2; ++s)
	{
		RestoreBodyPose(s);
	}
	ReleaseLocalView(LocalViewPrisoner.Get(), true);
	RestoreSeatedView();
	// G-20 / G-21: a table that goes away mid-game (destroyed, its level streamed out) gives both stakes back (no
	// payout), ends both sessions and stands both players up behind their stools. A level transition or quitting
	// tears the whole world down: nothing is moved then.
	if (HasAuthority() && (EndPlayReason == EEndPlayReason::Destroyed || EndPlayReason == EEndPlayReason::RemovedFromWorld))
	{
		const bool bRefund = State == EArmWrestleState::Fight && bStakesIn;
		State = EArmWrestleState::Idle; // the sessions ending below find nothing to settle
		bStakesIn = false;
		for (int32 i = 0; i < 2; ++i)
		{
			if (OccupiedMask & (1 << i))
			{
				if (bRefund)
				{
					PayOut(i, Stake);
				}
				TellSide(i, bRefund ? FString::Printf(TEXT("Masa kalktı, $%d geri verildi."), Stake) : FString(TEXT("Masa kalktı.")), true);
			}
		}
		ClearTable();
	}
	Super::EndPlay(EndPlayReason);
}

void AArmWrestleTable::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyPlatformLayout();
}

void AArmWrestleTable::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority() && Contestants.Num() != 2)
	{
		Contestants.SetNum(2);
	}
	if (URYTactileFX::ShowsCosmetics(this) && GetLevel())
	{
		VisualTick.Table = this;
		VisualTick.RegisterTickFunction(GetLevel());
		VisualTick.AddPrerequisite(this, PrimaryActorTick); // the replicated state of this frame first
	}
}

void AArmWrestleTable::ApplyPlatformLayout()
{
	for (int32 s = 0; s < 2; ++s)
	{
		const FRotator Turn(0.f, s == 0 ? 0.f : 180.f, 0.f);
		auto Put = [this, s, &Turn](const TArray<TObjectPtr<UStaticMeshComponent>>& Parts, const FVector2D& Spot, float Z)
		{
			if (Parts.IsValidIndex(s) && Parts[s])
			{
				Parts[s]->SetRelativeLocationAndRotation(ToSide(s, FVector(Spot, Z)), Turn);
			}
		};
		Put(StoolSeats, FVector2D(-StoolDistance, 0.f), 0.f);
		Put(ElbowPads, PadSpot, TableHeight);
		Put(GripPegs, PegSpot, TableHeight);
		Put(StakePiles, StakeSpot, TableHeight);
		auto Dress = [s](const TArray<TObjectPtr<UStaticMeshComponent>>& Parts, const TArray<TObjectPtr<UMaterialInterface>>& Mats)
		{
			if (Parts.IsValidIndex(s) && Parts[s] && Mats.IsValidIndex(s) && Mats[s])
			{
				for (int32 m = 0; m < Parts[s]->GetNumMaterials(); ++m)
				{
					Parts[s]->SetMaterial(m, Mats[s]);
				}
			}
		};
		Dress(StoolSeats, StoolMaterials);
		Dress(ElbowPads, PadMaterials);
		if (SeatAnchors.IsValidIndex(s) && SeatAnchors[s])
		{
			// the seated capsule's bottom (the feet's floor), facing the other side: A looks +X, B looks -X
			SeatAnchors[s]->SetRelativeLocation(SideSeatLocal(s));
			SeatAnchors[s]->SetRelativeRotation(Turn);
		}
	}
	if (InteractBox)
	{
		InteractBox->SetRelativeLocation(FVector(0.f, 0.f, 60.f));
		InteractBox->SetBoxExtent(FVector(StoolDistance + 24.f, 50.f, 60.f));
	}
}

void AArmWrestleTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AArmWrestleTable, State);
	DOREPLIFETIME(AArmWrestleTable, SecondsLeft);
	DOREPLIFETIME(AArmWrestleTable, Balance);
	DOREPLIFETIME(AArmWrestleTable, Contestants);
	DOREPLIFETIME(AArmWrestleTable, OccupiedMask);
	DOREPLIFETIME(AArmWrestleTable, Grip);
	DOREPLIFETIME(AArmWrestleTable, CrampLeft);
	DOREPLIFETIME(AArmWrestleTable, BraceMask);
	DOREPLIFETIME(AArmWrestleTable, SurgeMask);
	DOREPLIFETIME(AArmWrestleTable, SpentMask);
	DOREPLIFETIME(AArmWrestleTable, CounterMask);
	DOREPLIFETIME(AArmWrestleTable, RematchMask);
	DOREPLIFETIME(AArmWrestleTable, LastWinner);
	DOREPLIFETIME(AArmWrestleTable, LastCounterSide);
	DOREPLIFETIME(AArmWrestleTable, Counters);
}

// ---------------------------------------------------------------------------------------------------------------
// Sides
// ---------------------------------------------------------------------------------------------------------------

int32 AArmWrestleTable::IndexOf(const ACH_Prisoner* Prisoner) const
{
	if (!Prisoner)
	{
		return INDEX_NONE;
	}
	for (int32 i = 0; i < 2; ++i)
	{
		if (Contestants.IsValidIndex(i) && Contestants[i] == Prisoner)
		{
			return i;
		}
	}
	return INDEX_NONE;
}

int32 AArmWrestleTable::GetSideOf(const ACH_Prisoner* Prisoner) const
{
	return IndexOf(Prisoner);
}

ACH_Prisoner* AArmWrestleTable::GetSidePrisoner(int32 Side) const
{
	return Contestants.IsValidIndex(Side) && IsValid(Contestants[Side]) ? Contestants[Side].Get() : nullptr;
}

FVector AArmWrestleTable::SideStandLocal(int32 Side) const
{
	return FVector(Side == 0 ? -StandUpDistance : StandUpDistance, 0.f, 0.f);
}

FVector AArmWrestleTable::SideSeatLocal(int32 Side) const
{
	const float X = FMath::Max(StoolDistance - SeatHipsBack, 10.f);
	return FVector(Side == 0 ? -X : X, 0.f, 0.f);
}

USceneComponent* AArmWrestleTable::GetSideSeat(int32 Side) const
{
	return SeatAnchors.IsValidIndex(Side) ? SeatAnchors[Side].Get() : nullptr;
}

FVector AArmWrestleTable::GetSideStoolLocation(int32 Side) const
{
	return GetActorTransform().TransformPosition(FVector(Side == 0 ? -StoolDistance : StoolDistance, 0.f, 0.f));
}

bool AArmWrestleTable::IsSeatedAt(const ACH_Prisoner* Prisoner, int32 Side) const
{
	const USceneComponent* Seat = GetSideSeat(Side);
	return Prisoner && Seat && Prisoner->IsSeated() && Prisoner->GetRootComponent()
		&& Prisoner->GetRootComponent()->GetAttachParent() == Seat;
}

FVector AArmWrestleTable::GetSideStandLocation(int32 Side) const
{
	return GetActorTransform().TransformPosition(SideStandLocal(Side));
}

float AArmWrestleTable::GetSideFacingYaw(int32 Side) const
{
	return FRotator::NormalizeAxis(GetActorRotation().Yaw + (Side == 0 ? 0.f : 180.f));
}

int32 AArmWrestleTable::PickSide(const ACH_Prisoner* Prisoner) const
{
	const bool bFree[2] = { (OccupiedMask & 1) == 0, (OccupiedMask & 2) == 0 };
	if (!bFree[0] && !bFree[1])
	{
		return INDEX_NONE;
	}
	if (bFree[0] != bFree[1] || !Prisoner)
	{
		return bFree[0] ? 0 : 1;
	}
	const FVector At = Prisoner->GetActorLocation();
	return FVector::DistSquared2D(At, GetSideStoolLocation(0)) <= FVector::DistSquared2D(At, GetSideStoolLocation(1)) ? 0 : 1;
}

bool AArmWrestleTable::PlaceAtSide(ACH_Prisoner* Prisoner, int32 Side) const
{
	USceneComponent* Seat = GetSideSeat(Side);
	UWorld* World = GetWorld();
	if (!Prisoner || !Seat || !World || Prisoner->IsSeated())
	{
		return false; // a prisoner in another seat (the rocket) gets up there first
	}
	// G-20: nobody is pushed aside: when another body stands where the seated one would be (on the stool, in the
	// knee room) the join is refused. Seated capsules have no collision: they never block this. G-180: only a body's capsule
	// counts: the arms and knees of the one already sitting reach over the table and kept the second player off his stool
	const float Radius = Prisoner->GetCapsuleComponent() ? Prisoner->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ArmWrestleSeat), false, Prisoner);
	Params.AddIgnoredActor(this);
	const FVector SeatAt = Seat->GetComponentLocation() + FVector(0.f, 0.f, HalfHeight);
	TArray<FOverlapResult> Found;
	World->OverlapMultiByObjectType(Found, SeatAt, FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn),
		FCollisionShape::MakeCapsule(Radius * 0.8f, HalfHeight * 0.8f), Params);
	if (Found.ContainsByPredicate([](const FOverlapResult& Hit) { return Cast<UCapsuleComponent>(Hit.GetComponent()) != nullptr; }))
	{
		return false;
	}
	// the character's own replicated seat: attached to the stool, walking off, the sitting pose on every machine (a
	// crouched joiner stands up for it at once)
	Prisoner->SitInSeat(Seat, ERYSeatPose::Stool);
	if (!IsSeatedAt(Prisoner, Side))
	{
		Prisoner->LeaveSeat(); // nothing half done
		return false;
	}
	// the view is the client's own: the server sets it there too (ClientSetRotation runs locally for the host)
	if (APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()))
	{
		const FRotator View(SideViewPitch, GetSideFacingYaw(Side), 0.f);
		PC->SetControlRotation(View);
		PC->ClientSetRotation(View, true);
	}
	Prisoner->ForceNetUpdate();
	return true;
}

void AArmWrestleTable::StandUpFromSide(ACH_Prisoner* Prisoner, int32 Side) const
{
	if (!HasAuthority() || !IsValid(Prisoner) || !IsSeatedAt(Prisoner, Side))
	{
		return;
	}
	Prisoner->LeaveSeat();
	// G-21: the view comes back level (the table had turned it down to the hands)
	const FRotator Face(0.f, GetSideFacingYaw(Side), 0.f);
	if (APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()))
	{
		PC->SetControlRotation(Face);
		PC->ClientSetRotation(Face, true);
	}
	// a stunned / fainted body is a ragdoll: it only leaves the seat (its own recovery puts it back on its feet)
	if (Prisoner->IsTased() || RYRagdoll::IsActive(Prisoner))
	{
		Prisoner->ForceNetUpdate();
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	// G-21: a step back behind the stool, else beside it or further round: each spot is traced down to the ground
	// (no stepping off a ledge, no starting inside a slope) and the standing capsule must fit there
	const UCapsuleComponent* Cap = Prisoner->GetCapsuleComponent();
	const float Radius = Cap ? Cap->GetScaledCapsuleRadius() : 34.f;
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const float Out = Side == 0 ? -1.f : 1.f;   // away from the table on this side (table X)
	const float Left = Side == 0 ? -1.f : 1.f;  // the player's left (table Y)
	const FVector2D Spots[] = {
		{ Out * StandUpDistance, 0.f }, { Out * StoolDistance, Left * 75.f }, { Out * StoolDistance, -Left * 75.f },
		{ Out * (StandUpDistance - 10.f), Left * 70.f }, { Out * (StandUpDistance - 10.f), -Left * 70.f },
		{ Out * (StandUpDistance + 45.f), 0.f }, { Out * StoolDistance, Left * 115.f }, { Out * StoolDistance, -Left * 115.f } };
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ArmWrestleStandUp), false, Prisoner);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, HalfHeight);
	const FTransform& TM = GetActorTransform();
	const float MaxStep = 45.f; // the ground there may be this much above / below the table's own
	for (const FVector2D& L : Spots)
	{
		const FVector Top = TM.TransformPosition(FVector(L.X, L.Y, MaxStep + HalfHeight * 2.f));
		const FVector Bottom = TM.TransformPosition(FVector(L.X, L.Y, -MaxStep));
		FHitResult Ground;
		if (!World->LineTraceSingleByChannel(Ground, Top, Bottom, ECC_Pawn, Params) || Ground.bStartPenetrating
			|| Ground.ImpactNormal.Z < 0.7f)
		{
			continue;
		}
		const FVector Loc = Ground.ImpactPoint + FVector(0.f, 0.f, HalfHeight + 3.f);
		if (World->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params))
		{
			continue;
		}
		if (Prisoner->TeleportTo(Loc, Face, false, true))
		{
			if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
			{
				Move->StopMovementImmediately();
			}
			Prisoner->ForceNetUpdate();
			return;
		}
	}
	// nowhere fits around the table: on the stool's side, just clear of the drum, raised until the standing capsule fits
	const FVector Stool = TM.TransformPosition(FVector(Out * FMath::Max(StoolDistance, 44.f + Radius), 0.f, 0.f));
	for (float Up = 0.f; Up <= 120.f; Up += 20.f)
	{
		const FVector Loc = Stool + FVector(0.f, 0.f, HalfHeight + 3.f + Up);
		if (!World->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params))
		{
			Prisoner->TeleportTo(Loc, Face, false, true);
			break;
		}
	}
	Prisoner->ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------------
// Server flow
// ---------------------------------------------------------------------------------------------------------------

float AArmWrestleTable::GetBalanceFor(const ACH_Prisoner* Prisoner) const
{
	return IndexOf(Prisoner) == 1 ? -Balance : Balance;
}

float AArmWrestleTable::GetGripFor(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx == INDEX_NONE ? 1.f : Grip[Idx];
}

bool AArmWrestleTable::IsCrampedFor(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx != INDEX_NONE && CrampLeft[Idx] > 0.f;
}

void AArmWrestleTable::Interact_Implementation(AController* Interactor)
{
	// Who: the server only, for the controller's own pawn. How far: CanPlay measures on the server. How often: one
	// join per controller per JoinCooldown, a side holds one prisoner; the stake is only checked here and taken from
	// both when the match starts (TryStartFight), so a player who leaves while waiting has nothing to lose.
	if (!HasAuthority())
	{
		return;
	}
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	if (!Player || !Prisoner)
	{
		return;
	}
	if (!CanPlay(Player))
	{
		Tell(Player, TEXT("Masaya biraz daha yaklaş."));
		return;
	}
	if (IndexOf(Prisoner) != INDEX_NONE)
	{
		Tell(Player, TEXT("Zaten masadasın."));
		return;
	}
	if (State == EArmWrestleState::Fight || State == EArmWrestleState::Over)
	{
		Tell(Player, TEXT("Masada maç var, bitmesini bekle."));
		return;
	}
	if (Prisoner->IsSeated())
	{
		Tell(Player, TEXT("Önce oturduğun yerden kalk."));
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (const double* Last = LastJoinTime.Find(Player); Last && Now - *Last < JoinCooldown)
	{
		return;
	}
	// a side whose player is no longer really there (tased, walked off, gone) is freed before anyone joins against
	// it: nobody is paid for a match the other never stood at (no stake is taken before the match starts)
	for (int32 i = 0; i < 2; ++i)
	{
		if ((OccupiedMask & (1 << i)) && !IsSideReady(i))
		{
			LeaveSide(i, TEXT("Masadan ayrıldın."));
		}
	}
	const int32 Side = PickSide(Prisoner);
	if (Side == INDEX_NONE)
	{
		Tell(Player, TEXT("İki taraf da dolu."));
		return;
	}
	const UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (!Stash || Stash->PersonalBlackMarketCoins < Stake)
	{
		Tell(Player, FString::Printf(TEXT("Bahis $%d, cebinde o kadar yok."), Stake));
		return;
	}
	LastJoinTime.Add(Player, Now);
	if (!PlaceAtSide(Prisoner, Side))
	{
		Tell(Player, TEXT("Taburenin yanında biri duruyor."));
		return;
	}
	if (Contestants.Num() != 2)
	{
		Contestants.SetNum(2);
	}
	Contestants[Side] = Prisoner;
	OccupiedMask |= 1 << Side;
	SideController[Side] = Player;
	SidePlayerState[Side] = Player->PlayerState;
	Prisoner->ReceiveControllerChangedDelegate.AddUniqueDynamic(this, &AArmWrestleTable::OnContestantControllerChanged);

	// G-15: the hands meet on the table in first person. G-153: there is no other way to play: without a session he gets up again
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player);
	if (!Tactile || !Tactile->ServerBeginSession(this))
	{
		ReleaseSide(Side);
		if (OccupiedMask == 0)
		{
			ClearTable();
		}
		Tell(Player, TEXT("Şu an oturamazsın."));
		ForceNetUpdate();
		return;
	}
	if (OccupiedMask != 3 || !TryStartFight())
	{
		if (OccupiedMask != 0)
		{
			State = EArmWrestleState::Waiting; // his display says that he waits and when the stake is taken
			SecondsLeft = 0.f;
		}
	}
	ForceNetUpdate();
}

bool AArmWrestleTable::CanPay(int32 Idx) const
{
	const ACH_Prisoner* P = GetSidePrisoner(Idx);
	const UCOMP_PrisonerStash* Stash = P ? P->GetStashComponent() : nullptr;
	return Stash && Stash->PersonalBlackMarketCoins >= Stake;
}

bool AArmWrestleTable::TryStartFight()
{
	// both stakes go in together, each checked by the server; a side that cannot pay any more is freed and the
	// other keeps waiting
	const bool bCanPay[2] = { CanPay(0), CanPay(1) };
	if (!bCanPay[0] || !bCanPay[1])
	{
		for (int32 i = 0; i < 2; ++i)
		{
			if (!bCanPay[i])
			{
				TellSide(i, FString::Printf(TEXT("Bahis $%d, cebinde o kadar yok."), Stake), false);
				ReleaseSide(i);
			}
		}
		if (OccupiedMask == 0)
		{
			ClearTable();
		}
		return false;
	}
	for (int32 i = 0; i < 2; ++i)
	{
		GetSidePrisoner(i)->GetStashComponent()->SpendPersonalCoins(Stake);
	}
	bStakesIn = true;
	StartFight();
	return true;
}

void AArmWrestleTable::StartFight()
{
	State = EArmWrestleState::Fight;
	SecondsLeft = MatchNumbers.CountSeconds + MatchNumbers.FightSeconds;
	LastWinner = -1;
	RematchMask = 0;
	LocalCounterTime = -10.0;
	Match.Start(MatchNumbers);
	CopyMatch();

	// The yard guard cannot resist watching (one who is after somebody has no time for it)
	WatchingGuard.Reset();
	bGuardTold = false;
	if (AAI_GuardPatrol* Guard = AAI_GuardPatrol::FindNearest(GetWorld(), GetActorLocation(), GuardRange); Guard && !Guard->bIsAlerted)
	{
		GuardSpot = GetActorLocation() - GetActorRightVector() * 260.f;
		WatchingGuard = Guard;
		Guard->DirectToLocation(GuardSpot, SecondsLeft, GetActorLocation(), EGuardAct::Watch);
	}
	ForceNetUpdate();
}

void AArmWrestleTable::CopyMatch()
{
	Balance = Match.Balance;
	for (int32 i = 0; i < 2; ++i)
	{
		Grip[i] = Match.Grip[i];
		CrampLeft[i] = Match.Cramp[i];
	}
	BraceMask = Match.BraceMask;
	SurgeMask = Match.SurgeMask;
	SpentMask = Match.SpentMask;
	CounterMask = Match.CounterMask;
}

void AArmWrestleTable::TellGuardWatches()
{
	// only what is true: he may have refused (night, the locked gate), be on his way or run after somebody
	const AAI_GuardPatrol* Guard = WatchingGuard.Get();
	if (bGuardTold || !Guard || Guard->bIsAlerted || FVector::DistSquared(Guard->GetActorLocation(), GuardSpot) > FMath::Square(220.f)
		|| FVector::DotProduct(Guard->GetActorForwardVector(), (GetActorLocation() - Guard->GetActorLocation()).GetSafeNormal2D()) < 0.7f)
	{
		return;
	}
	bGuardTold = true;
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
		const ACH_Prisoner* P = GetPrisoner(PC);
		if (P && FVector::DistSquared(P->GetActorLocation(), GetActorLocation()) <= FMath::Square(GuardRange))
		{
			Tell(PC, TEXT("Gardiyan bilek güreşine daldı, arkasını görmüyor."));
		}
	}
}

int32 AArmWrestleTable::SideOfController(const AController* Controller) const
{
	if (!Controller)
	{
		return INDEX_NONE;
	}
	for (int32 i = 0; i < 2; ++i)
	{
		if ((OccupiedMask & (1 << i)) && (SideController[i].Get() == Controller
			|| (Controller->PlayerState && SidePlayerState[i].Get() == Controller->PlayerState)))
		{
			return i;
		}
	}
	return INDEX_NONE;
}

void AArmWrestleTable::TellSide(int32 Idx, const FString& Message, bool bGood)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(SideController[Idx].Get());
	if (!Player)
	{
		const ACH_Prisoner* P = GetSidePrisoner(Idx);
		Player = P ? Cast<APC_PrisonerController>(P->GetController()) : nullptr;
	}
	// (gone: the money still lands in their record, PayOut)
	Tell(Player, Message, bGood ? ENotifySeverity::Success : ENotifySeverity::Warning);
}

int32 AArmWrestleTable::StakeHeldFor(const ACH_Prisoner* Prisoner)
{
	if (Prisoner)
	{
		for (TActorIterator<AArmWrestleTable> It(Prisoner->GetWorld()); It; ++It)
		{
			if (It->bStakesIn && (It->GetSidePrisoner(0) == Prisoner || It->GetSidePrisoner(1) == Prisoner))
			{
				return Stake;
			}
		}
	}
	return 0;
}

void AArmWrestleTable::PayOut(int32 Idx, int32 Amount)
{
	if (Amount <= 0 || Idx < 0 || Idx > 1)
	{
		return;
	}
	APlayerState* PS = SidePlayerState[Idx].Get();
	// the pawn still belongs to its player: its stash is the live money
	if (ACH_Prisoner* P = GetSidePrisoner(Idx); P && P->GetPlayerState() && (!PS || P->GetPlayerState() == PS))
	{
		if (UCOMP_PrisonerStash* Stash = P->GetStashComponent())
		{
			Stash->AddPersonalCoins(Amount);
			return;
		}
	}
	APS_Prisoner* RYPS = Cast<APS_Prisoner>(PS);
	if (!RYPS)
	{
		UE_LOG(LogTemp, Warning, TEXT("RY arm wrestle: side %d left with no player state, $%d not paid"), Idx, Amount);
		return;
	}
	if (RYPS->IsRecordPending())
	{
		// the pawn left (CH_Prisoner::UnPossessed captured the stash): the record is what the next pawn and the
		// logout snapshot take, so the money goes there, once
		FRYPrisonerRecord Rec = RYPS->GetRecord();
		Rec.Coins += Amount;
		RYPS->SetPendingRecord(Rec);
	}
	else if (ACH_Prisoner* NewPawn = RYPS->GetPawn<ACH_Prisoner>())
	{
		// already on a new body that took the record
		if (UCOMP_PrisonerStash* Stash = NewPawn->GetStashComponent())
		{
			Stash->AddPersonalCoins(Amount);
		}
	}
	else
	{
		FRYPrisonerRecord Rec = RYPS->BuildRecord(nullptr);
		Rec.Coins += Amount;
		RYPS->SetPendingRecord(Rec);
	}
}

void AArmWrestleTable::ReleaseSide(int32 Idx)
{
	if (Idx < 0 || Idx > 1)
	{
		return;
	}
	ACH_Prisoner* P = Contestants.IsValidIndex(Idx) ? Contestants[Idx].Get() : nullptr;
	// G-21: the slot is free first: whatever the clean-up below calls back finds a fully released side
	if (Contestants.IsValidIndex(Idx))
	{
		Contestants[Idx] = nullptr;
	}
	OccupiedMask &= ~(1 << Idx);
	SideController[Idx].Reset();
	SidePlayerState[Idx].Reset();
	RematchMask = 0; // nobody to wrestle again with
	if (IsValid(P))
	{
		P->ReceiveControllerChangedDelegate.RemoveDynamic(this, &AArmWrestleTable::OnContestantControllerChanged);
		URYTactileComponent* T = P->GetTactileComponent();
		if (T && T->GetActiveStation() == this)
		{
			T->ServerEndSession(ERYTactileEndReason::Finished);
		}
		// G-20: whoever leaves the side (the match is over, got up, walked off, tased, left) gets up from the stool
		StandUpFromSide(P, Idx);
	}
}

void AArmWrestleTable::LeaveSide(int32 Idx, const TCHAR* Why)
{
	if (Idx < 0 || Idx > 1 || !(OccupiedMask & (1 << Idx)))
	{
		return;
	}
	if (State == EArmWrestleState::Fight)
	{
		Finish(1 - Idx, true); // left the match: the stake stays on the table for the opponent
		return;
	}
	if (State == EArmWrestleState::Over)
	{
		// G-21: paid already: a player who gets up, is tased or leaves during the result goes at once
		ReleaseSide(Idx);
		if (OccupiedMask == 0)
		{
			ClearTable();
		}
		ForceNetUpdate();
		return;
	}
	// waiting: nothing was taken yet, only the side is freed
	if (Why)
	{
		TellSide(Idx, Why, false);
	}
	ReleaseSide(Idx);
	if (OccupiedMask == 0)
	{
		ClearTable();
	}
	ForceNetUpdate();
}

void AArmWrestleTable::OnContestantControllerChanged(APawn* Pawn, AController* OldController, AController* NewController)
{
	if (!HasAuthority())
	{
		return;
	}
	const int32 Idx = IndexOf(Cast<ACH_Prisoner>(Pawn));
	if (Idx != INDEX_NONE && NewController != SideController[Idx].Get())
	{
		LeaveSide(Idx, nullptr);
	}
}

bool AArmWrestleTable::IsStillSitting(int32 Idx) const
{
	// G-21: still on this table's stool too (a teleport, another seat or an admin mode took him off it: he left)
	const ACH_Prisoner* Prisoner = GetSidePrisoner(Idx);
	return Prisoner && Prisoner->GetController() == SideController[Idx].Get() && IsSeatedAt(Prisoner, Idx)
		&& CanPlay(Cast<APC_PrisonerController>(Prisoner->GetController()));
}

bool AArmWrestleTable::IsSideReady(int32 Idx) const
{
	if (!IsStillSitting(Idx))
	{
		return false;
	}
	const ACH_Prisoner* Prisoner = GetSidePrisoner(Idx);
	const URYTactileComponent* T = Prisoner->GetTactileComponent();
	return !T || T->GetActiveStation() == this;
}

void AArmWrestleTable::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// a new match starts with a clean local HUD memory (no "Karsi hamle!" left over from the last one)
	if (State == EArmWrestleState::Fight && PrevSeenState != EArmWrestleState::Fight)
	{
		LocalCounterTime = -10.0;
	}
	PrevSeenState = State;
	// (the cosmetics run in VisualTick, late in the frame)
	if (!HasAuthority() || State == EArmWrestleState::Idle)
	{
		return;
	}

	SecondsLeft = FMath::Max(0.f, SecondsLeft - DeltaSeconds);
	if (State != EArmWrestleState::Waiting)
	{
		TellGuardWatches();
	}

	if (State == EArmWrestleState::Over)
	{
		// G-21: tased, fainted or taken away during the result: that side goes at once (it is paid already)
		for (int32 i = 0; i < 2; ++i)
		{
			if ((OccupiedMask & (1 << i)) && !IsStillSitting(i))
			{
				ReleaseSide(i);
			}
		}
		if (RematchMask == (RematchOpen | 3))
		{
			// both want it and may still have spent their money meanwhile (a deal by voice, a bribe)
			const bool bCanPay[2] = { CanPay(0), CanPay(1) };
			if (bCanPay[0] && bCanPay[1])
			{
				TryStartFight();
				return;
			}
			for (int32 i = 0; i < 2; ++i)
			{
				TellSide(i, bCanPay[i] ? FString(TEXT("Rakibinin parası bahse yetmiyor.")) : FString::Printf(TEXT("Bahis $%d, cebinde o kadar yok."), Stake), false);
			}
			SecondsLeft = 0.f;
		}
		if (OccupiedMask != 3)
		{
			SecondsLeft = FMath::Min(SecondsLeft, 1.f); // alone: no other round, he gets up soon
		}
		if (SecondsLeft <= 0.f || OccupiedMask == 0)
		{
			ClearTable();
		}
		return;
	}

	if (State == EArmWrestleState::Waiting)
	{
		// no clock: the one at the table waits for an opponent until they step off (nothing was taken yet)
		for (int32 i = 0; i < 2; ++i)
		{
			if ((OccupiedMask & (1 << i)) && !IsStillSitting(i))
			{
				const ACH_Prisoner* Gone = GetSidePrisoner(i);
				LeaveSide(i, Gone && Gone->IsTased() ? TEXT("Şoklandın, yerin boşaldı.") : TEXT("Masadan uzaklaştın."));
				return;
			}
		}
		if (OccupiedMask == 0)
		{
			ClearTable();
		}
		return;
	}

	const bool bHere0 = IsStillSitting(0);
	const bool bHere1 = IsStillSitting(1);
	if (!bHere0 || !bHere1)
	{
		Finish(bHere0 ? 0 : (bHere1 ? 1 : -1), true);
		return;
	}

	if (IsCounting())
	{
		return; // 3, 2, 1: nothing pressed counts yet, for nobody
	}

	// G-15: who braces (RMB held on their own tactile session); the rest is the rules' (ArmWrestleRules.h)
	uint8 Braces = 0;
	for (int32 i = 0; i < 2; ++i)
	{
		const ACH_Prisoner* C = GetSidePrisoner(i);
		const URYTactileComponent* T = C ? C->GetTactileComponent() : nullptr;
		if (T && T->GetActiveStation() == this && T->IsAltHeld())
		{
			Braces |= 1 << i;
		}
	}
	Match.Step(DeltaSeconds, Braces);
	CopyMatch();
	if (Match.IsPinned() || SecondsLeft <= 0.f)
	{
		Finish(Match.Leader());
	}
}

void AArmWrestleTable::Finish(int32 WinnerIdx, bool bForfeit)
{
	// The result and the payout are the server's: both stakes ($Stake each) went in when the match started. Paid
	// once (the state leaves Fight first, so a leave caused by the clean-up cannot settle again), to the player
	// even when their pawn is already gone (PayOut).
	if (State != EArmWrestleState::Fight)
	{
		return;
	}
	// G-153: gone while it still counted 3, 2, 1: nothing was wrestled, both stakes go back
	const bool bNoMatch = bForfeit && IsCounting();
	const bool bPinned = Match.IsPinned();
	if (bNoMatch)
	{
		WinnerIdx = -1;
	}
	State = EArmWrestleState::Over;
	OverSince = GetWorld()->GetTimeSeconds();
	const bool bPay = bStakesIn;
	bStakesIn = false;
	if (bPay && (WinnerIdx == 0 || WinnerIdx == 1)) // G-173
	{
		RYStats::Add(SidePlayerState[WinnerIdx].Get(), ERYStat::Gambled, Stake);
		RYStats::Add(SidePlayerState[1 - WinnerIdx].Get(), ERYStat::Gambled, -Stake);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		if (!(OccupiedMask & (1 << i)))
		{
			continue;
		}
		FString Msg;
		bool bGood = false;
		if (WinnerIdx < 0)
		{
			if (bPay)
			{
				PayOut(i, Stake);
			}
			Msg = FString::Printf(TEXT("%s, $%d geri verildi."), bNoMatch ? TEXT("Maç başlamadan bitti") : TEXT("Berabere"), Stake);
			bGood = true;
		}
		else if (i == WinnerIdx)
		{
			if (bPay)
			{
				PayOut(i, Stake * 2);
			}
			Msg = FString::Printf(TEXT("%s +$%d"), bForfeit ? TEXT("Rakibin masadan kalktı, kazandın!") : bPinned ? TEXT("Bileği büktün!") : TEXT("Süre doldu, öndeydin!"), Stake * 2);
			bGood = true;
		}
		else
		{
			Msg = bForfeit ? FString::Printf(TEXT("Masadan kalktın, bahsi rakibin aldı. -$%d"), Stake)
				: FString::Printf(TEXT("%s kazandı. -$%d"), *NameOf(GetSidePrisoner(1 - i)), Stake);
		}
		TellSide(i, Msg, bGood);
	}
	LastWinner = static_cast<int8>(FMath::Clamp(WinnerIdx, -1, 1));
	BraceMask = SurgeMask = SpentMask = CounterMask = 0;
	if (bForfeit)
	{
		ClearTable();
		return;
	}
	// the pinned hands stay for a moment; G-153: then both may ask for another round, if both have the money
	RematchMask = OccupiedMask == 3 && CanPay(0) && CanPay(1) ? RematchOpen : 0;
	SecondsLeft = MatchNumbers.ResultSeconds + (RematchMask ? MatchNumbers.RematchSeconds : 0.f);
	ForceNetUpdate();
}

void AArmWrestleTable::ClearTable()
{
	// Idle first: the sessions ending below report back (Finished) and must find nothing to settle
	State = EArmWrestleState::Idle;
	bStakesIn = false;
	for (int32 i = 0; i < 2; ++i)
	{
		ReleaseSide(i);
	}
	SecondsLeft = 0.f;
	Balance = 0.f;
	BraceMask = SurgeMask = SpentMask = CounterMask = RematchMask = 0;
	OccupiedMask = 0;
	WatchingGuard.Reset();
	Contestants.Init(nullptr, 2);
	ForceNetUpdate();
}

FText AArmWrestleTable::GetInteractPrompt_Implementation() const
{
	switch (State)
	{
	case EArmWrestleState::Waiting:
		return RYUseKeys::Line(ERYUse::Ride, FString::Printf(TEXT("Rakip Ol - Bilek Güreşi ($%d)"), Stake));
	case EArmWrestleState::Fight:
	case EArmWrestleState::Over:
		return FText::FromString(TEXT("Bilek Güreşi Sürüyor"));
	default:
		return RYUseKeys::Line(ERYUse::Ride, FString::Printf(TEXT("Bilek Güreşi - Tabureye Otur ($%d)"), Stake));
	}
}

// ---------------------------------------------------------------------------------------------------------------
// G-15: the arms on the table
// ---------------------------------------------------------------------------------------------------------------

bool AArmWrestleTable::IsBracing(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx != INDEX_NONE && (BraceMask & (1 << Idx)) != 0;
}

bool AArmWrestleTable::IsSurging(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx != INDEX_NONE && (SurgeMask & (1 << Idx)) != 0;
}

FText AArmWrestleTable::TactileHint() const
{
	return FText::FromString(TEXT("[SOL TIK] Bastır  |  [SAĞ TIK] Diren  |  [F] Kalk"));
}

void AArmWrestleTable::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	// The tactile component has checked owner, range and rate; the side comes from the server's own record
	if (!HasAuthority() || Action != ERYTactileAction::Press)
	{
		return;
	}
	const ACH_Prisoner* Prisoner = GetPrisoner(PC);
	const int32 Idx = IndexOf(Prisoner);
	if (Idx == INDEX_NONE)
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	const double SincePress = Now - LastPressTime[Idx];
	LastPressTime[Idx] = Now;
	if (State == EArmWrestleState::Over)
	{
		// G-153: he wants another round: a press of its own once the result has been seen, not the last of the hammering
		if ((RematchMask & RematchOpen) && Now - OverSince >= MatchNumbers.ResultSeconds && SincePress >= CalmPress)
		{
			RematchMask |= 1 << Idx;
			ForceNetUpdate();
		}
		return;
	}
	if (State != EArmWrestleState::Fight || IsCounting())
	{
		return; // waiting for the other hand, or it still counts 3, 2, 1: presses do nothing
	}
	const URYTactileComponent* T = Prisoner->GetTactileComponent();
	if (Match.Press(Idx, T && T->IsAltHeld()))
	{
		// held on through the opponent's surge and struck as it ended
		LastCounterSide = static_cast<uint8>(Idx);
		++Counters;
		OnRep_Counters();
	}
}

void AArmWrestleTable::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (Reason == ERYTactileEndReason::Finished)
	{
		return;
	}
	// got up ([E] / Esc), walked off, was tased or the pawn is going away (then the controller has no pawn any
	// more: the side is found by the controller / player state that took it)
	int32 Idx = IndexOf(GetPrisoner(PC));
	if (Idx == INDEX_NONE)
	{
		Idx = SideOfController(PC);
	}
	if (Idx != INDEX_NONE)
	{
		LeaveSide(Idx, Reason == ERYTactileEndReason::Cancelled ? nullptr : TEXT("Masadan ayrıldın."));
	}
}

void AArmWrestleTable::EndTactileSessions()
{
	for (int32 i = 0; i < 2; ++i)
	{
		ACH_Prisoner* C = GetSidePrisoner(i);
		URYTactileComponent* T = C ? C->GetTactileComponent() : nullptr;
		if (T && T->GetActiveStation() == this)
		{
			T->ServerEndSession(ERYTactileEndReason::Finished);
		}
	}
}

void AArmWrestleTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	// G-19: owning client, cosmetics only (the server judges the press): anticipation on release, impact on press,
	// follow-through from the springs. Nothing here changes the result.
	const int32 Me = IndexOf(Prisoner);
	if (!Prisoner || Me == INDEX_NONE || !GetWorld())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bFight = State == EArmWrestleState::Fight && !IsCounting();
	const bool bCramped = CrampLeft[Me] > 0.f;
	const FVector Clasp = ClaspWorld();
	// FOV punches at most every 0.15 s from input (a held key or a scroll wheel cannot stack them)
	const bool bCanPunch = Now - LastFovPunchTime >= 0.15;
	switch (Action)
	{
	case ERYTactileAction::Press:
	{
		LocalStreak = Now - LastLocalPressTime < 0.4 ? LocalStreak + 1 : 1;
		LastLocalPressTime = Now;
		LocalPressTimes.Add(Now);
		if (!bFight)
		{
			URYTactileFX::CameraKick(Prisoner, FVector(0.6f, 0.f, 0.f));
			break;
		}
		if (bCramped)
		{
			// the arm does not answer: a dull judder, no push
			URYTactileFX::CameraKick(Prisoner, FVector(0.f, 0.6f, -0.4f), FRotator(0.f, 0.f, 0.8f));
			URYTactileFX::SoundThrottled(this, PressThrottle, 0.12f, nullptr, ERYProcSfx::Click, Clasp, 0.25f, 0.6f);
			break;
		}
		++LocalPressesFelt;
		const float Streak = (SpentMask & (1 << Me)) ? 0.f : static_cast<float>(FMath::Min(LocalStreak, 14)); // a spent arm has no drive
		const bool bSurging = (SurgeMask & (1 << Me)) != 0;
		// impact: the view drives into the table, the hands give a little towards my side
		URYTactileFX::CameraKick(Prisoner, FVector(1.4f + 0.06f * Streak, 0.f, -0.5f), FRotator(-0.6f - 0.03f * Streak, 0.f, (LocalStreak & 1) ? 0.35f : -0.35f));
		NudgeSpring.Kick(WinSign(Me) * ((SpentMask & (1 << Me)) ? 15.f : 55.f + 3.f * Streak));
		if (bSurging && bCanPunch)
		{
			LastFovPunchTime = Now;
			URYTactileFX::FovPunch(Prisoner, -1.2f);
		}
		URYTactileFX::SoundThrottled(this, PressThrottle, 0.085f, PressSound, ERYProcSfx::Strain, Clasp, 0.4f, 0.88f + 0.035f * Streak);
		break;
	}
	case ERYTactileAction::Release:
		if (bFight && !bCramped)
		{
			// anticipation of the next push: the body loads back a touch
			URYTactileFX::CameraKick(Prisoner, FVector(-0.45f, 0.f, 0.15f), FRotator(0.25f, 0.f, 0.f));
		}
		break;
	case ERYTactileAction::AltPress:
		if (bFight)
		{
			// bracing: set the shoulder, the view tightens
			URYTactileFX::CameraKick(Prisoner, FVector(-1.2f, 0.f, -0.6f), FRotator(-0.4f, 0.f, 0.f));
			if (bCanPunch)
			{
				LastFovPunchTime = Now;
				URYTactileFX::FovPunch(Prisoner, -1.5f);
			}
			URYTactileFX::SoundThrottled(this, StrainThrottle, 0.35f, StrainSound, ERYProcSfx::Strain, Clasp, 0.3f, 0.75f);
		}
		break;
	default:
		break;
	}
}

void AArmWrestleTable::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	if (!IsValid(Prisoner))
	{
		return;
	}
	// G-19: the hands are on the table: the tool and the first-person arm in front of the camera are put away, so
	// the arm on the table reads as "my arm"
	LocalStowedViewMeshes = URYTactileFX::StowViewTools(Prisoner, true);
	LocalViewPrisoner = Prisoner;

	// the view is the client's own: the server's ClientSetRotation turns the yaw, but a remote client's pitch came
	// back level (G-19 test), so the owning machine looks down at the hands itself (view only, nothing judged on it)
	APlayerController* PC = Cast<APlayerController>(Prisoner->GetController());
	if (PC && PC->IsLocalController())
	{
		// the side list may replicate after the session: then only the pitch (the server's ClientSetRotation turns)
		const int32 Side = IndexOf(Prisoner);
		const float Yaw = Side == INDEX_NONE ? PC->GetControlRotation().Yaw : GetSideFacingYaw(Side);
		PC->SetControlRotation(FRotator(SideViewPitch, Yaw, 0.f));
	}
}

void AArmWrestleTable::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	const int32 Me = IndexOf(Prisoner);
	if (!Prisoner || Me == INDEX_NONE || !GetWorld())
	{
		return;
	}
	// how hard I am pressing right now (presses in the last second)
	const double Now = GetWorld()->GetTimeSeconds();
	LocalPressTimes.RemoveAll([Now](double T) { return Now - T > 1.0; });
	LocalPressRate = static_cast<float>(LocalPressTimes.Num());
	if (State != EArmWrestleState::Fight)
	{
		return;
	}
	// the view trembles with the strain: an even match, the opponent's surge, my own pace, holding a brace
	const int32 Opp = 1 - Me;
	const float Close = 1.f - FMath::Clamp(FMath::Abs(Balance), 0.f, 1.f);
	float Strain = 0.12f + 0.25f * Close + FMath::Min(LocalPressRate / 9.f, 1.f) * 0.25f;
	Strain += (SurgeMask & (1 << Opp)) ? 0.3f : 0.f;
	Strain += (BraceMask & (1 << Me)) ? 0.2f : 0.f;
	Strain += CrampLeft[Me] > 0.f ? 0.35f : 0.f;
	URYTactileFX::CameraTremor(Prisoner, Strain);
}

void AArmWrestleTable::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	// the feel layer blends out on its own (a slam's dip still finishes)
	ReleaseLocalView(Prisoner, false);
}

void AArmWrestleTable::ReleaseLocalView(ACH_Prisoner* Prisoner, bool bImmediately)
{
	if (IsValid(Prisoner))
	{
		URYTactileFX::StowViewTools(Prisoner, false);
		URYTactileFX::StopFeel(Prisoner, bImmediately);
	}
	if (!Prisoner || Prisoner == LocalViewPrisoner.Get())
	{
		LocalViewPrisoner.Reset();
	}
	LocalStowedViewMeshes = 0;
	LocalPressTimes.Reset();
	LocalPressRate = 0.f;
	LocalStreak = 0;
}

FVector AArmWrestleTable::ClaspWorld() const
{
	return GetActorTransform().TransformPosition(LastClaspLocal.IsZero() ? TableTopLocal() + FVector(0.f, 0.f, ClaspHeight) : LastClaspLocal);
}

int32 AArmWrestleTable::CountStep() const
{
	if (State != EArmWrestleState::Fight)
	{
		return INDEX_NONE;
	}
	const float ToGo = SecondsLeft - MatchNumbers.FightSeconds;
	if (ToGo > 0.f)
	{
		return FMath::Clamp(2 - FMath::FloorToInt(ToGo * 3.f / FMath::Max(MatchNumbers.CountSeconds, 0.1f)), 0, 2);
	}
	return ToGo > -0.6f ? 3 : INDEX_NONE;
}

FString AArmWrestleTable::GetLocalCountdown() const
{
	static const TCHAR* Steps[] = { TEXT("3"), TEXT("2"), TEXT("1"), TEXT("BASTIR!") };
	const int32 Step = CountStep();
	return Step == INDEX_NONE ? FString() : FString(Steps[Step]);
}

bool AArmWrestleTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	// Owning client: replicated table state and this machine's clock only
	const int32 Me = IndexOf(Local);
	const int32 Opp = Me == INDEX_NONE ? INDEX_NONE : 1 - Me;
	Out.Title = INVTEXT("Bilek güreşi");
	Out.bPanelAside = true; // G-19: the hands fill the lower middle of the view
	const bool bFight = State == EArmWrestleState::Fight;
	const bool bOver = State == EArmWrestleState::Over;
	const bool bOppHere = Opp != INDEX_NONE && (OccupiedMask & (1 << Opp)) != 0;
	const FString Bet = FString::Printf(TEXT("$%d"), Stake);

	if (!bFight && !bOver)
	{
		Out.Subtitle = INVTEXT("Rakip bekleniyor");
		Out.Status = FText::FromString(Bet + TEXT(" bahis, maç başlayınca alınır"));
		Out.StatusTone = ERYTactileHudTone::Neutral;
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("F"), INVTEXT("Kalk"), true));
		return true;
	}

	Out.Subtitle = bOppHere ? FText::FromString(FString::Printf(TEXT("Rakip: %s"), *NameOf(GetSidePrisoner(Opp)))) : INVTEXT("Rakip kalktı");
	const uint8 MyBit = Me != INDEX_NONE ? 1 << Me : 0;
	const uint8 OppBit = Opp != INDEX_NONE ? 1 << Opp : 0;

	if (bOver)
	{
		// G-153: the result, then the question of another round
		const bool bWon = Me != INDEX_NONE && LastWinner == Me;
		const bool bAsk = (RematchMask & RematchOpen) && SecondsLeft < MatchNumbers.RematchSeconds;
		const bool bIAsked = (RematchMask & MyBit) != 0;
		const FString Result = LastWinner < 0 ? TEXT("Berabere.") : (bWon ? TEXT("Kazandın!") : TEXT("Kaybettin."));
		Out.Status = FText::FromString(!bAsk ? Result : bIAsked ? FString(TEXT("Rakibin cevabı bekleniyor"))
			: (RematchMask & OppBit) ? FString(TEXT("Rakibin rövanş istiyor")) : Result + TEXT(" Rövanş?"));
		Out.StatusTone = LastWinner < 0 || bIAsked ? ERYTactileHudTone::Neutral : (bWon ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad);
		if (bAsk)
		{
			Out.Progress = FMath::Clamp(SecondsLeft / FMath::Max(MatchNumbers.RematchSeconds, 0.1f), 0.f, 1.f);
			Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d sn"), FMath::CeilToInt(SecondsLeft)));
			Out.Controls.Add(FRYTactileHudControl(RYMouse::Left(), FText::FromString(FString::Printf(TEXT("Rövanş (%s)"), *Bet)), !bIAsked));
		}
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("F"), INVTEXT("Kalk")));
		return true;
	}

	const float FightLeft = FMath::Min(SecondsLeft, MatchNumbers.FightSeconds);
	Out.Progress = FMath::Clamp(FightLeft / FMath::Max(MatchNumbers.FightSeconds, 0.1f), 0.f, 1.f);
	Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d sn"), FMath::CeilToInt(FightLeft)));

	// who is ahead is seen on the hands; how much is left in the arm is not
	const bool bCramped = Me != INDEX_NONE && CrampLeft[Me] > 0.f;
	const float MyGrip = Me != INDEX_NONE ? Grip[Me] : 1.f;
	FRYTactileHudMeter GripMeter;
	GripMeter.Label = INVTEXT("Kavrama");
	GripMeter.Value = FMath::Clamp(MyGrip, 0.f, 1.f);
	GripMeter.ZoneMin = 0.35f;
	GripMeter.ZoneMax = 1.f;
	GripMeter.Tone = bCramped ? ERYTactileHudTone::Bad : (MyGrip < 0.35f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good);
	GripMeter.ValueText = bCramped ? INVTEXT("Kramp") : FText::FromString(FString::Printf(TEXT("%%%d"), FMath::RoundToInt(MyGrip * 100.f)));
	Out.Meters.Add(GripMeter);

	const float Mine = GetBalanceFor(Local);
	const bool bOppSurge = (SurgeMask & OppBit) != 0;
	const bool bMeBrace = (BraceMask & MyBit) != 0;
	const bool bMySpent = (SpentMask & MyBit) != 0;
	const bool bStrike = (CounterMask & MyBit) != 0;
	const bool bCounting = IsCounting();
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	auto Say = [&Out](const FText& Text, ERYTactileHudTone Tone)
	{
		Out.Status = Text;
		Out.StatusTone = Tone;
	};
	if (const FString Count = GetLocalCountdown(); !Count.IsEmpty())
	{
		Say(FText::FromString(Count), bCounting ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good);
	}
	else if (bCramped)
	{
		Say(INVTEXT("Kramp girdi, kolun kaydı"), ERYTactileHudTone::Bad);
	}
	else if (bStrike)
	{
		// the moment the whole game is about
		Say(bMeBrace ? INVTEXT("Sağ tuşu bırak ve bastır!") : INVTEXT("Şimdi bastır!"), ERYTactileHudTone::Good);
	}
	else if (Now - LocalCounterTime < 1.0)
	{
		const bool bMine = Me != INDEX_NONE && LastCounterSide == Me;
		Say(bMine ? INVTEXT("Karşı hamle!") : INVTEXT("Rakip karşı hamle yaptı"), bMine ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad);
	}
	else if (bOppSurge)
	{
		Say(bMeBrace ? INVTEXT("Dayan, yüklenmesi bitince bastır") : INVTEXT("Rakip yükleniyor, diren!"), ERYTactileHudTone::Warn);
	}
	else if (bMySpent)
	{
		Say(INVTEXT("Kolun yoruldu, biraz dinlen"), ERYTactileHudTone::Warn);
	}
	else if (SpentMask & OppBit)
	{
		Say(INVTEXT("Rakibin kolu yoruldu, bastır!"), ERYTactileHudTone::Good);
	}
	else if (MyGrip < 0.35f)
	{
		Say(bMeBrace ? INVTEXT("Kavraman bitiyor, direnmeyi bırak") : INVTEXT("Kavraman bitiyor, yavaşla"), ERYTactileHudTone::Warn);
	}
	else if (SurgeMask & MyBit)
	{
		Say(INVTEXT("Yükleniyorsun, kolun yorulmadan dur"), ERYTactileHudTone::Neutral);
	}
	else if (FMath::Abs(Mine) > 0.5f)
	{
		Say(Mine > 0.f ? INVTEXT("Az kaldı, bastır!") : INVTEXT("Dayan!"), Mine > 0.f ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad);
	}

	Out.Controls.Add(FRYTactileHudControl(RYMouse::Left(), INVTEXT("Bastır"), !bCounting && !bCramped && !bMySpent && !bOppSurge));
	Out.Controls.Add(FRYTactileHudControl(RYMouse::Right(), INVTEXT("Diren (basılı tut)"), bOppSurge));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("F"), bCounting ? INVTEXT("Kalk") : INVTEXT("Kalk (bahis gider)")));
	return true;
}

void AArmWrestleTable::OnRep_Counters()
{
	if (Counters != SeenCounters)
	{
		++LocalCountersSeen;
		LocalCounterTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
		// G-19 feel only in a live fight this machine saw start (a late joiner / a table coming into relevancy with old
		// counters plays nothing)
		if (URYTactileFX::ShowsCosmetics(this) && State == EArmWrestleState::Fight && bSawFightStart)
		{
			// G-19: hit-stop: the hands freeze for a beat, then the counter side snaps them over (overshoot)
			const int32 Side = FMath::Clamp<int32>(LastCounterSide, 0, 1);
			FreezeTimer = 0.09f;
			PendingNudge += WinSign(Side) * 260.f;
			const FVector At = ClaspWorld();
			URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Chips(FLinearColor(0.7f, 0.6f, 0.45f), 8));
			URYTactileFX::Sound(this, CounterSound, ERYProcSfx::Crack, At, 0.9f, 1.1f);
			TableShake.Kick(-35.f);
			ACH_Prisoner* Local = FindLocalPrisoner();
			const int32 Me = IndexOf(Local);
			if (Me != INDEX_NONE)
			{
				URYTactileFX::HitStop(Local, 0.09f, 0.45f);
				if (Me == Side)
				{
					URYTactileFX::FovPunch(Local, -5.f);
					URYTactileFX::CameraKick(Local, FVector(3.f, 0.f, -1.f), FRotator(-1.5f, 0.f, 0.f));
					URYTactileFX::ScreenFlash(Local, FLinearColor(1.f, 0.95f, 0.8f), 0.25f, 0.2f);
				}
				else
				{
					URYTactileFX::CameraKick(Local, FVector(-2.f, 0.f, -2.f), FRotator(-3.f, 0.f, 2.5f));
				}
			}
			else
			{
				URYTactileFX::ShakeNearby(this, At, 900.f, 0.18f);
			}
		}
	}
	SeenCounters = Counters;
}

FVector AArmWrestleTable::TableTopLocal() const
{
	return FVector(0.f, 0.f, TableHeight);
}

// ---------------------------------------------------------------------------------------------------------------
// G-19: the feel (everything below is cosmetic, per machine, from the replicated state)
// ---------------------------------------------------------------------------------------------------------------

ACH_Prisoner* AArmWrestleTable::FindLocalPrisoner() const
{
	if (!GetWorld())
	{
		return nullptr;
	}
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* PC = It->Get();
		if (PC && PC->IsLocalController())
		{
			return Cast<ACH_Prisoner>(PC->GetPawn());
		}
	}
	return nullptr;
}

namespace
{
	/** Which table poses which body on this machine: a body is snapshotted by one table side only (a side swap or a
	 *  walk to another table gives it back first, so a leaned body is never taken as the base) */
	TMap<TWeakObjectPtr<ACH_Prisoner>, TWeakObjectPtr<AArmWrestleTable>> GPosedBy;

	const FName RightArmBone(TEXT("RightArm"));
	const FName LeftArmBone(TEXT("LeftArm"));
	const FName HipsBone(TEXT("Hips"));
}

void AArmWrestleTable::DressArms(int32 Side, const ACH_Prisoner* Body, const FLinearColor& Flush)
{
	const UCOMP_Avatar* Avatar = Body ? Body->GetAvatarComponent() : nullptr;
	if (!Avatar)
	{
		return;
	}
	// the arms are those of whoever sits there: his skin, a sleeve in the colour of his top, or a bare upper arm
	const FLinearColor Top = Avatar->GetTopColor();
	const bool bSleeve = Avatar->HasLongSleeves();
	for (int32 r = Side * RigsPerSide; r < (Side + 1) * RigsPerSide; ++r)
	{
		if (!ArmRigs.IsValidIndex(r) || !ArmRigs[r] || !ArmRigs[r]->IsVisible())
		{
			continue;
		}
		if (ArmSkins[r])
		{
			ArmSkins[r]->SetVectorParameterValue(TEXT("SkinTone"), Avatar->GetSkinTone() * Flush);
		}
		if (ArmSleeves[r] && Top.A > 0.f)
		{
			ArmSleeves[r]->SetVectorParameterValue(TEXT("TintA"), Top);
		}
		if (ArmRigs[r]->IsMaterialSectionShown(1, 0) != bSleeve)
		{
			ArmRigs[r]->ShowMaterialSection(1, 1, bSleeve, 0);
			ArmRigs[r]->ShowMaterialSection(2, 2, !bSleeve, 0);
		}
	}
}

void AArmWrestleTable::BuildArmParts()
{
	USkeletalMesh* const Meshes[RigsPerSide] = { ClaspArmMesh, OpenArmMesh, GripArmMesh };
	for (int32 s = 0; s < 2; ++s)
	{
		for (int32 k = 0; k < RigsPerSide; ++k)
		{
			UPoseableMeshComponent* Rig = NewObject<UPoseableMeshComponent>(this, *FString::Printf(TEXT("ArmRig%s%d"), SideName(s), k));
			Rig->SetupAttachment(RootComponent);
			Rig->SetRelativeRotation(FRotator(0.f, s == 0 ? 0.f : 180.f, 0.f));
			Rig->SetSkinnedAssetAndUpdate(Meshes[k]);
			Rig->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Rig->SetCanEverAffectNavigation(false);
			Rig->SetBoundsScale(2.f); // the bounds are the rest pose's
			// G-167: the skin of the shared body on the hand and on the bare upper arm, the cloth of its jumpsuit on the sleeve
			UMaterialInterface* Skin = Rig->GetMaterial(0);
			UMaterialInterface* Cloth = Rig->GetMaterial(1);
			ArmSkins.Add(Skin ? UMaterialInstanceDynamic::Create(Skin, this) : nullptr);
			ArmSleeves.Add(Cloth ? UMaterialInstanceDynamic::Create(Cloth, this) : nullptr);
			Rig->SetMaterial(0, ArmSkins.Last());
			Rig->SetMaterial(1, ArmSleeves.Last());
			Rig->SetMaterial(2, ArmSkins.Last());
			Rig->ShowMaterialSection(2, 2, false, 0);
			Rig->SetVisibility(false);
			Rig->PrimaryComponentTick.bStartWithTickEnabled = false; // PoseArm refreshes it
			Rig->RegisterComponent();
			ArmRigs.Add(Rig);
		}
	}

	// the drawn table top: a copy of the real one with no collision (the real one, BlockAll, never moves); the elbow
	// pads and the grip pegs ride on it
	if (TableMesh && TableMesh->GetStaticMesh())
	{
		TableTopVisual = NewObject<UStaticMeshComponent>(this, TEXT("TableTopVisual"));
		TableTopVisual->SetStaticMesh(TableMesh->GetStaticMesh());
		TableTopVisual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		TableTopVisual->SetCanEverAffectNavigation(false);
		TableTopVisual->SetupAttachment(RootComponent);
		TableTopVisual->SetRelativeTransform(TableMesh->GetRelativeTransform());
		TableTopVisual->RegisterComponent();
		for (int32 m = 0; m < TableMesh->GetNumMaterials(); ++m)
		{
			TableTopVisual->SetMaterial(m, TableMesh->GetMaterial(m));
		}
		TableMesh->SetVisibility(false);
	}
	for (UStaticMeshComponent* C : ElbowPads)
	{
		if (C)
		{
			BounceParts.Add(C);
			BounceRest.Add(C->GetRelativeLocation());
		}
	}
	for (UStaticMeshComponent* C : GripPegs)
	{
		if (C)
		{
			BounceParts.Add(C);
			BounceRest.Add(C->GetRelativeLocation());
		}
	}
	for (UStaticMeshComponent* C : StakePiles)
	{
		if (C)
		{
			BounceParts.Add(C);
			BounceRest.Add(C->GetRelativeLocation());
		}
	}
}

void AArmWrestleTable::ShowArm(int32 Side, EArmRig Kind, bool bShow)
{
	const int32 i = Side * RigsPerSide + Kind;
	if (ArmRigs.IsValidIndex(i) && ArmRigs[i] && ArmRigs[i]->IsVisible() != bShow)
	{
		ArmRigs[i]->SetVisibility(bShow);
	}
}

bool AArmWrestleTable::GetArmRest(const UPoseableMeshComponent* Rig, FArmRest& Out)
{
	const USkinnedAsset* Asset = Rig ? Rig->GetSkinnedAsset() : nullptr;
	if (!Asset)
	{
		return false;
	}
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	auto Rest = [&Ref](FName Name, FTransform& T)
	{
		int32 Bone = Ref.FindBoneIndex(Name);
		if (Bone == INDEX_NONE)
		{
			return false;
		}
		T = FTransform::Identity;
		for (; Bone != INDEX_NONE; Bone = Ref.GetParentIndex(Bone))
		{
			T = T * Ref.GetRefBonePose()[Bone];
		}
		return true;
	};
	return Rest(ArmBoneName, Out.Arm) && Rest(ForeArmBoneName, Out.Fore) && Rest(HandBoneName, Out.Hand);
}

void AArmWrestleTable::PoseArm(UPoseableMeshComponent* Rig, const FVector& Shoulder, const FQuat& Turn, const FVector& TurnAt, const FVector& Shift, float Bounce)
{
	FArmRest Rest;
	if (!GetArmRest(Rig, Rest))
	{
		return;
	}
	const FVector S0 = Rest.Arm.GetLocation();
	const FVector E0 = Rest.Fore.GetLocation();
	const FVector W0 = Rest.Hand.GetLocation();
	const FVector Up(0.f, 0.f, Bounce);
	const FVector E = TurnAt + Turn.RotateVector(E0 - TurnAt) + Up;
	const FVector W = TurnAt + Turn.RotateVector(W0 - TurnAt) + Up + Shift;

	// the hand keeps exactly the turn (two hands stay locked into each other), the forearm follows the wrist
	const FVector Fore0 = W0 - E0;
	const FQuat ForeTurn = FQuat::FindBetweenVectors(Turn.RotateVector(Fore0), W - E) * Turn;

	// the upper arm reaches from the body's shoulder to the elbow; it rolls with the forearm as a real shoulder does
	const FVector D0 = E0 - S0;
	const FVector D = E - Shoulder;
	const FQuat Swing = FQuat::FindBetweenVectors(D0, D);
	const FQuat Frame0 = FRotationMatrix::MakeFromXZ(D0, FVector::CrossProduct(D0, Fore0)).ToQuat();
	const FQuat Frame = FRotationMatrix::MakeFromXZ(D, FVector::CrossProduct(D, W - E)).ToQuat();
	const FQuat ArmTurn = FQuat::Slerp(Swing, Frame * Frame0.Inverse(), 0.65f);
	const float Stretch = FMath::Clamp(static_cast<float>(D.Size() / FMath::Max(D0.Size(), 1.0)), 0.75f, 1.45f);
	const FVector Along = Rest.Arm.GetRotation().UnrotateVector(D0.GetSafeNormal()).GetAbs();

	const FTransform Arm(ArmTurn * Rest.Arm.GetRotation(), E - D.GetSafeNormal() * D0.Size() * Stretch,
		Rest.Arm.GetScale3D() * (FVector::OneVector + Along * (Stretch - 1.f)));
	const FTransform Fore(ForeTurn * Rest.Fore.GetRotation(), E, Rest.Fore.GetScale3D());
	const FTransform Hand(Turn * Rest.Hand.GetRotation(), W, Rest.Hand.GetScale3D());
	Rig->SetBoneTransformByName(ArmBoneName, Arm, EBoneSpaces::ComponentSpace); // parents first
	Rig->SetBoneTransformByName(ForeArmBoneName, Fore, EBoneSpaces::ComponentSpace);
	Rig->SetBoneTransformByName(HandBoneName, Hand, EBoneSpaces::ComponentSpace);
	Rig->RefreshBoneTransforms(); // this frame: the arms move after the components have ticked
	Rig->MarkRenderDynamicDataDirty();
}

void AArmWrestleTable::PoseArms(const FArmsFrame& Frame)
{
	for (int32 s = 0; s < 2; ++s)
	{
		UPoseableMeshComponent* const* Rigs = reinterpret_cast<UPoseableMeshComponent* const*>(&ArmRigs[s * RigsPerSide]);
		// both forearms turn about the line through the two elbows, so the elbows stay on their pads: + tilt goes to table
		// -Y (side A's left), as right hands pin. In B's own view the same turn goes the other way
		const float Degrees = Frame.Tilt / 90.f * PinDegrees * (s == 0 ? 1.f : -1.f);
		for (const EArmRig Kind : { ClaspRig, OpenRig })
		{
			FArmRest Rest;
			if (Rigs[Kind] && Rigs[Kind]->IsVisible() && GetArmRest(Rigs[Kind], Rest))
			{
				const FVector Elbow = Rest.Fore.GetLocation();
				const FVector Axis = FVector(-Elbow.X, -Elbow.Y, 0.f).GetSafeNormal();
				PoseArm(Rigs[Kind], ToSide(s, Frame.RightShoulder[s]), FQuat(Axis, FMath::DegreesToRadians(Degrees)), FVector(0.f, 0.f, Elbow.Z),
					ToSide(s, Frame.Shift), Frame.Bounce);
			}
		}
		if (Rigs[GripRig] && Rigs[GripRig]->IsVisible())
		{
			PoseArm(Rigs[GripRig], ToSide(s, Frame.LeftShoulder[s]), FQuat::Identity, FVector::ZeroVector,
				FVector(0.f, 0.f, -1.2f * Frame.Squeeze[s]) + ToSide(s, Frame.Shift) * 0.4f, Frame.Bounce);
		}
	}
}

void AArmWrestleTable::PreviewArms(float Tilt, bool bWaitingOnly, FVector RightShoulderA, FVector LeftShoulderA)
{
	if (ArmRigs.Num() == 0)
	{
		BuildArmParts();
	}
	FArmsFrame Frame;
	Frame.Tilt = Tilt;
	for (int32 s = 0; s < 2; ++s)
	{
		const bool bThere = s == 0 || !bWaitingOnly;
		ShowArm(s, ClaspRig, !bWaitingOnly);
		ShowArm(s, OpenRig, bThere && bWaitingOnly);
		ShowArm(s, GripRig, bThere);
		StakePiles[s]->SetVisibility(bThere);
		Frame.RightShoulder[s] = ToSide(s, RightShoulderA);
		Frame.LeftShoulder[s] = ToSide(s, LeftShoulderA);
	}
	PoseArms(Frame);
}

void AArmWrestleTable::ApplyBounce(float Bounce)
{
	if (TableTopVisual && TableMesh)
	{
		TableTopVisual->SetRelativeLocation(TableMesh->GetRelativeLocation() + FVector(0.f, 0.f, Bounce));
	}
	for (int32 i = 0; i < BounceParts.Num() && i < BounceRest.Num(); ++i)
	{
		if (USceneComponent* C = BounceParts[i].Get())
		{
			C->SetRelativeLocation(BounceRest[i] + FVector(0.f, 0.f, Bounce));
		}
	}
}

FVector AArmWrestleTable::ShoulderLocal(int32 Side, ACH_Prisoner* P, bool bLeft) const
{
	// the arm's own rest pose is where the sitting clip has the shoulder: right for my own arms in first person (my body is
	// not drawn and may not be animated) and for a body that is not here
	FArmRest Rest;
	const int32 Rig = Side * RigsPerSide + (bLeft ? GripRig : ClaspRig);
	FVector Guess(-50.f, bLeft ? -20.f : 17.f, TableHeight + 18.f);
	if (ArmRigs.IsValidIndex(Rig) && GetArmRest(ArmRigs[Rig], Rest))
	{
		Guess = Rest.Arm.GetLocation();
	}
	if (IsValid(P) && !(P->IsLocallyControlled() && !P->IsThirdPerson()))
	{
		const USkeletalMeshComponent* M = P->GetMesh();
		const FName Bone = bLeft ? LeftArmBone : RightArmBone;
		if (M && M->GetBoneIndex(Bone) != INDEX_NONE)
		{
			return GetActorTransform().InverseTransformPosition(M->GetBoneLocation(Bone));
		}
	}
	else if (IsValid(P))
	{
		// G-167: my own upper arm is drawn a little longer, backwards: its end would stand in the lower corner of the view
		Guess += (Guess - Rest.Fore.GetLocation()) * 0.25f;
	}
	return ToSide(Side, Guess);
}

bool AArmWrestleTable::IsAtTable(int32 Side, const ACH_Prisoner* P) const
{
	if (P->IsLocallyControlled() && !P->IsThirdPerson())
	{
		return true; // my body is not drawn
	}
	FArmRest Rest;
	const USkeletalMeshComponent* M = P->GetMesh();
	const int32 Rig = Side * RigsPerSide + ClaspRig;
	if (!M || M->GetBoneIndex(RightArmBone) == INDEX_NONE || !ArmRigs.IsValidIndex(Rig) || !GetArmRest(ArmRigs[Rig], Rest))
	{
		return true;
	}
	const FVector Shoulder = GetActorTransform().InverseTransformPosition(M->GetBoneLocation(RightArmBone));
	const double Reach = FVector::Dist(Rest.Arm.GetLocation(), Rest.Fore.GetLocation());
	return FVector::Dist(Shoulder, ToSide(Side, Rest.Fore.GetLocation())) < Reach * 1.35;
}

void AArmWrestleTable::HideArmBone(int32 Side, USkeletalMeshComponent* M, FName Bone)
{
	if (!M || HiddenBones[Side].Contains(Bone) || M->GetBoneIndex(Bone) == INDEX_NONE)
	{
		return;
	}
	M->HideBoneByName(Bone, PBO_None);
	HiddenBones[Side].Add(Bone);
	// what that hand holds (a tool on the body, its reel, upgrades) goes with it: each primitive on its own (no
	// propagation), only those that were showing, and lights (the flashlight beam) stay on. Restored exactly.
	for (USceneComponent* C : M->GetAttachChildren())
	{
		const FName Socket = C ? C->GetAttachSocketName() : NAME_None;
		const FName At = Socket.IsNone() ? NAME_None : M->GetSocketBoneName(Socket);
		if (!C || At.IsNone() || !(At == Bone || M->BoneIsChildOf(At, Bone)))
		{
			continue;
		}
		TArray<USceneComponent*> Tree;
		C->GetChildrenComponents(true, Tree);
		Tree.Insert(C, 0);
		for (USceneComponent* T : Tree)
		{
			if (Cast<UPrimitiveComponent>(T) && !T->bHiddenInGame)
			{
				T->SetHiddenInGame(true);
				HiddenAttachments[Side].Add(T);
			}
		}
	}
}

void AArmWrestleTable::RestoreBodyPose(int32 Side)
{
	if (Side < 0 || Side > 1)
	{
		return;
	}
	ACH_Prisoner* P = LeanPawn[Side].Get();
	USkeletalMeshComponent* M = P ? P->GetMesh() : nullptr;
	if (P && bBaseSaved[Side])
	{
		// the character's own mesh offset comes back exactly (plus whatever else moved it meanwhile, e.g. a crouch)
		TrueBaseLoc[Side] += P->GetBaseTranslationOffset() - WrittenBaseLoc[Side];
		P->CacheInitialMeshOffset(TrueBaseLoc[Side], TrueBaseRot[Side].Rotator());
		if (M && !M->IsSimulatingPhysics())
		{
			M->SetRelativeLocationAndRotation(P->GetBaseTranslationOffset(), P->GetBaseRotationOffset());
		}
	}
	bBaseSaved[Side] = false;
	if (M)
	{
		for (const FName& Bone : HiddenBones[Side])
		{
			M->UnHideBoneByName(Bone);
		}
	}
	for (const TWeakObjectPtr<USceneComponent>& C : HiddenAttachments[Side])
	{
		if (C.IsValid())
		{
			C->SetHiddenInGame(false);
		}
	}
	if (P)
	{
		if (const TWeakObjectPtr<AArmWrestleTable>* PosedBy = GPosedBy.Find(P); PosedBy && PosedBy->Get() == this)
		{
			GPosedBy.Remove(P);
		}
	}
	HiddenBones[Side].Reset();
	HiddenAttachments[Side].Reset();
	LeanPawn[Side].Reset();
	LocalLeanDegrees[Side] = 0.f;
	LeanFwd[Side].Snap(0.f);
	LeanSide[Side].Snap(0.f);
}

void AArmWrestleTable::UpdateBodyPose(int32 Side, ACH_Prisoner* P, float DeltaSeconds, float TiltNorm, float Strain)
{
	if (P != LeanPawn[Side].Get())
	{
		RestoreBodyPose(Side);
	}
	USkeletalMeshComponent* M = P ? P->GetMesh() : nullptr;
	if (!M || M->IsSimulatingPhysics() || P->IsTased())
	{
		// a ragdoll / a knockdown owns the mesh: let go (the arm comes back; the ragdoll recovery resets the offset)
		RestoreBodyPose(Side);
		return;
	}
	if (!LeanPawn[Side].IsValid())
	{
		// a body posed elsewhere (the other side of this table, another table) is given back there first
		for (auto It = GPosedBy.CreateIterator(); It; ++It)
		{
			if (!It.Key().IsValid() || !It.Value().IsValid())
			{
				It.RemoveCurrent();
			}
		}
		if (const TWeakObjectPtr<AArmWrestleTable>* PosedBy = GPosedBy.Find(P))
		{
			if (AArmWrestleTable* T = PosedBy->Get())
			{
				for (int32 k = 0; k < 2; ++k)
				{
					if (T->LeanPawn[k].Get() == P)
					{
						T->RestoreBodyPose(k);
					}
				}
			}
		}
		LeanPawn[Side] = P;
		GPosedBy.Add(P, this);
	}
	// the animated arms are replaced by the table's arms (the drawn arms start at the shoulder bones)
	HideArmBone(Side, M, RightArmBone);
	HideArmBone(Side, M, LeftArmBone);

	// lean targets: into the table while wrestling, harder when surging; both bodies sway with the hands towards the
	// pinning side; at the pin the winner drives over the table, the loser is dragged and recoils
	float Fwd = 0.f;
	float Sway = 0.f;
	const bool bOver = State == EArmWrestleState::Over;
	if (State == EArmWrestleState::Waiting)
	{
		Fwd = LeanForwardDegrees * 0.4f;
	}
	else if (State == EArmWrestleState::Fight)
	{
		Fwd = LeanForwardDegrees * (0.8f + 0.45f * Strain);
		Sway = LeanSideDegrees * TiltNorm;
	}
	else if (bOver)
	{
		const float Age = GetWorld() ? static_cast<float>(GetWorld()->GetTimeSeconds() - OverStartTime) : 1.f;
		const float Hold = 1.f - FMath::Clamp((Age - 0.55f) / 0.5f, 0.f, 1.f); // ease back before the table clears
		if (LastWinner >= 0)
		{
			Fwd = (LastWinner == Side ? LeanForwardDegrees * 1.8f : -LeanForwardDegrees * 0.3f) * Hold;
			Sway = LeanSideDegrees * 1.25f * WinSign(LastWinner) * Hold;
		}
	}
	LeanFwd[Side].Update(Fwd, DeltaSeconds, 2.6f, 0.75f);
	LeanSide[Side].Update(Sway, DeltaSeconds, 2.2f, 0.7f);

	const FVector Up = FVector::UpVector;
	const FVector Forward = P->GetActorForwardVector().GetSafeNormal2D();
	const FVector PinDir = -GetActorRightVector(); // + tilt = side A winning = the hands go to table -Y
	const FVector UpW = (Up + Forward * FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(LeanFwd[Side].Value, -25.f, 30.f)))
		+ PinDir * FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(LeanSide[Side].Value, -25.f, 25.f)))).GetSafeNormal();
	const FQuat LeanWorld = FQuat::FindBetweenNormals(Up, UpW);
	const FQuat ActorQ = P->GetActorQuat();
	const FQuat LeanActor = ActorQ.Inverse() * LeanWorld * ActorQ;
	// G-20: a seated body leans from the hips (the pose's hips bone; the seat height as a guess) and slides a touch
	// into the table on the cushion
	const FVector Step(FMath::Max(0.f, LeanFwd[Side].Value) * 0.25f, 0.f, 0.f);
	// the lean goes into the character's own base mesh offset too: the engine's network smoothing (a listen server
	// smoothing a remote player, a client smoothing the others) rewrites the mesh from that base, so it keeps the lean.
	// The true base is taken once, from a body no table has posed (above), and given back exactly in RestoreBodyPose.
	if (!bBaseSaved[Side])
	{
		TrueBaseLoc[Side] = P->GetBaseTranslationOffset();
		TrueBaseRot[Side] = P->GetBaseRotationOffset();
		bBaseSaved[Side] = true;
	}
	else
	{
		TrueBaseLoc[Side] += P->GetBaseTranslationOffset() - WrittenBaseLoc[Side];
	}
	FVector Pivot = FVector(-SeatHipsBack, 0.f, TrueBaseLoc[Side].Z + SeatHeight + 13.f);
	if (M->GetBoneIndex(HipsBone) != INDEX_NONE)
	{
		// the hips in the body's unleaned frame (component space through the true base offset)
		const FVector HipsCS = M->GetSocketTransform(HipsBone, RTS_Component).GetLocation() * M->GetRelativeScale3D();
		Pivot = TrueBaseLoc[Side] + TrueBaseRot[Side].RotateVector(HipsCS);
	}
	const FVector NewLoc = Pivot + LeanActor.RotateVector(TrueBaseLoc[Side] - Pivot) + Step;
	const FQuat NewRot = LeanActor * TrueBaseRot[Side];
	P->CacheInitialMeshOffset(NewLoc, NewRot.Rotator());
	WrittenBaseLoc[Side] = P->GetBaseTranslationOffset();
	M->SetRelativeLocationAndRotation(NewLoc, NewRot);
	LocalLeanDegrees[Side] = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(static_cast<float>(UpW.Z), -1.f, 1.f)));
}

void AArmWrestleTable::UpdateSeatedView(ACH_Prisoner* Local, int32 Me)
{
	// G-20: the local player seated at this table sees from a seated eye: the first-person camera goes down to the
	// sitting head (the character's own camera code only writes it while crouching or tased: that wins, then this
	// takes over again). Given back exactly when the player gets up.
	const bool bSeated = Me != INDEX_NONE && IsSeatedAt(Local, Me) && !Local->IsTased();
	if (!bSeated)
	{
		if (IsValid(Local) && Local->IsTased())
		{
			SeatedCamera.Reset(); // the knockdown camera owns it now (it ends on the standing eye itself)
		}
		RestoreSeatedView();
		if (bLocalWasSeated && IsValid(Local) && !Local->IsTased())
		{
			// G-21: up from the stool: the view comes back level (the server says so too, this is the owner's own)
			if (APlayerController* PC = Cast<APlayerController>(Local->GetController()); PC && PC->IsLocalController())
			{
				PC->SetControlRotation(FRotator(0.f, PC->GetControlRotation().Yaw, 0.f));
			}
		}
		bLocalWasSeated = false;
		return;
	}
	UCameraComponent* Cam = SeatedCamera.Get();
	if (!Cam || Cam->GetOwner() != Local)
	{
		RestoreSeatedView();
		TInlineComponentArray<UCameraComponent*> Cams(Local);
		for (UCameraComponent* C : Cams)
		{
			if (C && C->GetFName() == TEXT("FirstPersonCamera"))
			{
				Cam = C;
				break;
			}
		}
		if (!Cam)
		{
			return;
		}
		SeatedCamera = Cam;
		// G-21: given back to the character's own default (not whatever a crouch / knockdown blend left in it)
		SeatedCameraRest = Cam->GetRelativeLocation();
		if (UObject* Defaults = Local->GetClass()->GetDefaultObject())
		{
			if (const UCameraComponent* DefCam = Cast<UCameraComponent>(Defaults->GetDefaultSubobjectByName(TEXT("FirstPersonCamera"))))
			{
				SeatedCameraRest = DefCam->GetRelativeLocation();
			}
		}
	}
	const float HalfHeight = Local->GetCapsuleComponent() ? Local->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 90.f;
	const FVector Eye(SeatedEyeForward, 0.f, SeatedEyeHeight - HalfHeight);
	if (!Cam->GetRelativeLocation().Equals(Eye, 0.1f))
	{
		Cam->SetRelativeLocation(Eye);
	}
	// just sat down: the seat's own facing came in level; the view turns down to the hands once (the owner's view only)
	if (!bLocalWasSeated)
	{
		bLocalWasSeated = true;
		if (APlayerController* PC = Cast<APlayerController>(Local->GetController()); PC && PC->IsLocalController())
		{
			PC->SetControlRotation(FRotator(SideViewPitch, GetSideFacingYaw(Me), 0.f));
		}
	}
}

void AArmWrestleTable::RestoreSeatedView()
{
	if (UCameraComponent* Cam = SeatedCamera.Get())
	{
		Cam->SetRelativeLocation(SeatedCameraRest);
	}
	SeatedCamera.Reset();
}

void AArmWrestleTable::UpdateMoments(ACH_Prisoner* Local, int32 Me, double Now)
{
	const bool bFight = State == EArmWrestleState::Fight;
	const FVector Clasp = ClaspWorld();

	// the first visual frame (a late joiner, a table coming into relevancy) only notes the state: no old moments
	if (!bVisInit)
	{
		bVisInit = true;
		PrevVisState = State;
		PrevSurgeMask = bFight ? SurgeMask : 0;
		for (int32 i = 0; i < 2; ++i)
		{
			bPrevCramp[i] = bFight && CrampLeft[i] > 0.f;
		}
		bSawFightStart = false;
		CountdownStep = 3;
		return;
	}

	// the hands lock: a clap, then 3-2-1 knocks and the "go" thump (only for a fight seen starting: the replicated
	// clock says how long it has been running)
	if (bFight && PrevVisState != EArmWrestleState::Fight)
	{
		bSawFightStart = MatchNumbers.CountSeconds + MatchNumbers.FightSeconds - SecondsLeft < 0.6f;
		CountdownStep = bSawFightStart ? -1 : 3;
		TiltSpring.Snap(Balance * 78.f);
		NudgeSpring.Snap(0.f);
		if (bSawFightStart)
		{
			TiltSpring.Snap(0.f);
			URYTactileFX::Sound(this, LockSound, ERYProcSfx::Thud, Clasp, 0.7f, 1.35f);
			TableShake.Kick(-20.f);
			if (Me != INDEX_NONE)
			{
				URYTactileFX::CameraKick(Local, FVector(3.f, 0.f, -1.f), FRotator(-1.2f, 0.f, 0.f));
				URYTactileFX::FovPunch(Local, -3.f);
			}
		}
	}
	if (!bFight)
	{
		bSawFightStart = false;
	}
	if (bFight && bSawFightStart)
	{
		const int32 Step = CountStep(); // G-153: the table's own clock: "push!" is the moment from which presses count
		if (Step != INDEX_NONE && Step != CountdownStep)
		{
			CountdownStep = Step;
			if (Step < 3)
			{
				URYTactileFX::Sound(this, CountdownSound, ERYProcSfx::Click, Clasp, 0.8f, 1.f + 0.12f * Step);
				if (Me != INDEX_NONE)
				{
					URYTactileFX::CameraKick(Local, FVector(0.8f, 0.f, 0.f), FRotator(-0.4f, 0.f, 0.f));
				}
			}
			else
			{
				URYTactileFX::Sound(this, GoSound, ERYProcSfx::Thud, Clasp, 0.9f, 1.f);
				TableShake.Kick(-30.f);
				if (Me != INDEX_NONE)
				{
					URYTactileFX::FovPunch(Local, -4.f);
					URYTactileFX::CameraKick(Local, FVector(2.5f, 0.f, -0.8f), FRotator(-1.f, 0.f, 0.f));
				}
			}
		}
	}

	// a surge starts: the hands lurch towards the surging side (overshoot), the surging player's view punches in
	for (int32 i = 0; i < 2; ++i)
	{
		const bool bNow = bFight && (SurgeMask & (1 << i)) != 0;
		const bool bWas = (PrevSurgeMask & (1 << i)) != 0;
		if (bNow && !bWas)
		{
			NudgeSpring.Kick(WinSign(i) * 90.f);
			URYTactileFX::SoundThrottled(this, StrainThrottle, 0.35f, StrainSound, ERYProcSfx::Strain, Clasp, 0.45f, 1.15f);
			if (Me == i)
			{
				LastFovPunchTime = Now;
				URYTactileFX::FovPunch(Local, -2.5f);
			}
			else if (Me != INDEX_NONE)
			{
				URYTactileFX::CameraKick(Local, FVector(-1.5f, 0.f, 0.f), FRotator(0.f, 0.f, WinSign(i) * 1.2f));
			}
		}
	}
	PrevSurgeMask = bFight ? SurgeMask : 0;

	// a cramp: the arm judders and goes pale, a red flash, a gasp
	for (int32 i = 0; i < 2; ++i)
	{
		const bool bCramp = bFight && CrampLeft[i] > 0.f;
		if (bCramp && !bPrevCramp[i])
		{
			++LocalCrampsSeen;
			CrampJudder[i] = 1.f;
			const float Sign = i == 0 ? -1.f : 1.f;
			const FVector Elbow = GetActorTransform().TransformPosition(TableTopLocal() + ToSide(Sign < 0.f ? 0 : 1, FVector(PadSpot, 6.f)));
			const ACH_Prisoner* P = GetSidePrisoner(i);
			URYTactileFX::Sound(this, CrampSound, ERYProcSfx::Strain, P ? P->GetActorLocation() : Elbow, 0.8f, 1.05f);
			if (Me == i)
			{
				URYTactileFX::ScreenFlash(Local, FLinearColor(1.f, 0.15f, 0.1f), 0.55f, 0.5f);
				URYTactileFX::CameraKick(Local, FVector(-2.f, 0.f, -2.f), FRotator(-2.5f, 0.f, 3.f));
			}
		}
		bPrevCramp[i] = bCramp;
	}

	// the end: a pin is slammed (the impact plays when the hand hits the table), a draw lets go
	if (State == EArmWrestleState::Over && PrevVisState == EArmWrestleState::Fight)
	{
		OverStartTime = Now;
		if (LastWinner >= 0)
		{
			bSlamPending = true;
			TiltSpring.Kick(WinSign(LastWinner) * 420.f);
			URYTactileFX::SoundThrottled(this, StrainThrottle, 0.2f, StrainSound, ERYProcSfx::Strain, Clasp, 0.7f, 0.8f);
		}
		else
		{
			URYTactileFX::Sound(this, SlamThudSound, ERYProcSfx::Thud, Clasp, 0.5f, 1.2f);
		}
	}
	if (State != EArmWrestleState::Over)
	{
		bSlamPending = false;
	}
}

void AArmWrestleTable::PlaySlamImpact(ACH_Prisoner* Local, int32 Me)
{
	bSlamPending = false;
	++LocalSlamsSeen;
	FreezeTimer = 0.06f; // the hit-stop on the impact frame, every machine
	const FVector Hand = ClaspWorld();
	const FVector ClaspL = GetActorTransform().InverseTransformPosition(Hand);
	const FVector TableSurface = GetActorTransform().TransformPosition(FVector(ClaspL.X, ClaspL.Y, TableTopLocal().Z));
	URYTactileFX::Sound(this, SlamSound, ERYProcSfx::Thud, Hand, 1.f, 0.9f);
	URYTactileFX::Sound(this, SlamThudSound, ERYProcSfx::Thud, Hand, 0.9f, 0.85f);
	URYTactileFX::Puff(this, TableSurface, GetActorUpVector(), FLinearColor(0.62f, 0.52f, 0.40f), 1.3f);
	TableShake.Kick(-120.f);
	// the yard hears it
	URYTactileFX::Sound(this, WinSound, ERYProcSfx::None, GetActorLocation() + FVector(0.f, 0.f, 200.f), 0.55f, 1.f);
	// everyone near feels it; the two at the table more
	URYTactileFX::ShakeNearby(this, Hand, 1500.f, 0.3f, Local && Me != INDEX_NONE ? Local : nullptr);
	if (Me != INDEX_NONE && Local)
	{
		URYTactileFX::HitStop(Local, 0.08f, 0.7f);
		if (Me == LastWinner)
		{
			// the winner rises over the table, the view opens up, a warm flash
			URYTactileFX::FovPunch(Local, 6.f);
			URYTactileFX::CameraKick(Local, FVector(-3.f, 0.f, 3.f), FRotator(3.f, 0.f, WinSign(Me) * -2.f));
			URYTactileFX::ScreenFlash(Local, FLinearColor(1.f, 0.85f, 0.35f), 0.35f, 0.45f);
		}
		else
		{
			// the loser's view is dragged down to the table
			URYTactileFX::CameraKick(Local, FVector(2.f, 0.f, -7.f), FRotator(-8.f, 0.f, WinSign(LastWinner) * 5.f));
			URYTactileFX::ScreenFlash(Local, FLinearColor(0.55f, 0.08f, 0.05f), 0.45f, 0.6f);
		}
	}
}

void AArmWrestleTable::UpdateArmVisuals(float DeltaSeconds)
{
	if (!URYTactileFX::ShowsCosmetics(this) || !GetWorld())
	{
		return;
	}
	const bool bShow = State != EArmWrestleState::Idle;
	const double Now = GetWorld()->GetTimeSeconds();
	ACH_Prisoner* Local = FindLocalPrisoner();
	const int32 Me = IndexOf(Local);

	UpdateMoments(Local, Me, Now);
	PrevVisState = State;
	UpdateSeatedView(Local, Me);

	if (!bShow)
	{
		// an idle table: nothing armed for the next match, no body posed
		for (int32 s = 0; s < 2; ++s)
		{
			RestoreBodyPose(s);
			CrampJudder[s] = 0.f;
		}
		LocalArmTilt = 0.f;
		TiltSpring.Snap(0.f);
		NudgeSpring.Snap(0.f);
		TableShake.Snap(0.f);
		PendingNudge = 0.f;
		FreezeTimer = 0.f;
		PrevVisBalance = 0.f;
		LocalPressRate = 0.f;
		for (int32 s = 0; s < 2; ++s)
		{
			ArmFlush[s] = 0.f;
			for (const EArmRig Kind : { ClaspRig, OpenRig, GripRig })
			{
				ShowArm(s, Kind, false);
			}
			StakePiles[s]->SetVisibility(false);
		}
		ApplyBounce(0.f);
		return;
	}
	if (ArmRigs.Num() == 0)
	{
		BuildArmParts();
	}

	// Waiting: only the waiting side's arm stands on its elbow pad; a match: both, hands clasped in the middle
	const bool bBoth = State == EArmWrestleState::Fight || State == EArmWrestleState::Over;
	const bool bFight = State == EArmWrestleState::Fight;
	const bool bResult = State == EArmWrestleState::Over && Now - OverStartTime < MatchNumbers.ResultSeconds;
	const bool bSideShown[2] = { bBoth || (OccupiedMask & 1) != 0, bBoth || (OccupiedMask & 2) != 0 };
	for (int32 s = 0; s < 2; ++s)
	{
		ShowArm(s, ClaspRig, bBoth);
		ShowArm(s, OpenRig, !bBoth && bSideShown[s]);
		// G-153: after the end the money is taken; a bet on the table again: he wants another round
		StakePiles[s]->SetVisibility(bSideShown[s] && (State != EArmWrestleState::Over || bResult || (RematchMask & (1 << s))));
	}

	// the bodies: all restores first, then the poses (a side swap or a player from another table is given back
	// before it is posed again)
	ACH_Prisoner* SideBody[2] = { nullptr, nullptr };
	for (int32 s = 0; s < 2; ++s)
	{
		SideBody[s] = bSideShown[s] && (OccupiedMask & (1 << s)) ? GetSidePrisoner(s) : nullptr;
		if (SideBody[s] && LeanPawn[s].Get() != SideBody[s] && !IsAtTable(s, SideBody[s]))
		{
			// still sitting down (or the seat has not arrived here yet): his own arms until his shoulder is in reach
			SideBody[s] = nullptr;
			ShowArm(s, OpenRig, false);
		}
	}
	for (int32 s = 0; s < 2; ++s)
	{
		if (LeanPawn[s].Get() != SideBody[s])
		{
			RestoreBodyPose(s);
		}
	}

	// ---- the tilt: the replicated balance through a spring (Balance arrives in network steps); pushes, surges and
	// counters kick it; at the end the winner slams the hand down (it bounces once off the table)
	float Target = 0.f;
	if (bFight)
	{
		Target = Balance * 78.f;
	}
	else if (bResult && LastWinner >= 0)
	{
		Target = WinSign(LastWinner) * 90.f; // (then the hands come up again, ready for another round)
	}
	if (FreezeTimer > 0.f)
	{
		FreezeTimer -= DeltaSeconds; // hit-stop: hold the frame
	}
	else
	{
		if (PendingNudge != 0.f)
		{
			NudgeSpring.Kick(PendingNudge);
			PendingNudge = 0.f;
		}
		const bool bSlam = bResult && LastWinner >= 0;
		TiltSpring.Update(Target, DeltaSeconds, bSlam ? 5.f : 3.f, bSlam ? 0.45f : 1.f);
		NudgeSpring.Update(0.f, DeltaSeconds, 5.5f, 0.42f);
		if (FMath::Abs(TiltSpring.Value) > 90.f)
		{
			// the back of the hand hits the table: stop and bounce
			TiltSpring.Value = FMath::Sign(TiltSpring.Value) * 90.f;
			TiltSpring.Velocity = -TiltSpring.Velocity * 0.22f;
		}
		TableShake.Update(0.f, DeltaSeconds, 11.f, 0.25f);
	}
	const float Tilt = FMath::Clamp(TiltSpring.Value + (bFight ? NudgeSpring.Value : 0.f), -90.f, 90.f);
	LocalArmTilt = Tilt;
	// the slam lands when the winner's hand reaches the table (on the winner's side: a lag spike cannot fire it early)
	if (bSlamPending && LastWinner >= 0 && (Tilt * WinSign(LastWinner) >= 86.f || Now - OverStartTime > 0.45))
	{
		PlaySlamImpact(Local, Me);
	}
	PrevVisBalance = Balance;

	// ---- strain: an even match strains most; surges, braces and (for me) my own pace add to it
	const float Close = 1.f - FMath::Clamp(FMath::Abs(Balance), 0.f, 1.f);
	float Strain = bFight ? 0.3f + 0.5f * Close : 0.f;
	Strain += bFight && SurgeMask != 0 ? 0.45f : 0.f;
	Strain += bFight && BraceMask != 0 ? 0.2f : 0.f;
	Strain += bFight && Me != INDEX_NONE ? FMath::Min(LocalPressRate / 8.f, 1.f) * 0.4f : 0.f;
	const float T = static_cast<float>(Now);
	const FVector Shiver = bFight ? URYTactileFX::Tremor(T, 0.2f + 0.9f * Strain) : FVector::ZeroVector;

	// ---- the bodies lean with the arms (first: the drawn upper arm starts at the leaning body's shoulder bone)
	const float TiltNorm = FMath::Clamp(Tilt / 78.f, -1.2f, 1.2f);
	for (int32 s = 0; s < 2; ++s)
	{
		if (SideBody[s])
		{
			const float SideStrain = Strain + (((SurgeMask | BraceMask) & (1 << s)) ? 0.4f : 0.f);
			UpdateBodyPose(s, SideBody[s], DeltaSeconds, TiltNorm, FMath::Min(SideStrain, 1.f));
		}
	}

	// ---- the arms (table space); the whole drum hops, the real one (collision) stays
	FArmsFrame Frame;
	Frame.Bounce = FMath::Abs(TableShake.Value);
	ApplyBounce(Frame.Bounce);
	Frame.Tilt = Tilt;
	Frame.Shift = FVector(0.f, Shiver.Y, Shiver.Z * 0.5f);
	if (!bBoth)
	{
		Frame.Tilt = FMath::Sin(T * 1.7f) * 5.f; // the open hand sways, inviting
	}
	for (int32 i = 0; i < 2; ++i)
	{
		ACH_Prisoner* Body = SideBody[i];
		// the free arm: drawn where the body's own left arm is hidden, or for me in first person (my body is not drawn)
		const bool bMyView = Body && Body->IsLocallyControlled() && !Body->IsThirdPerson();
		ShowArm(i, GripRig, bSideShown[i] && Body && (bMyView || HiddenBones[i].Contains(LeftArmBone)));
		CrampJudder[i] = FMath::Max(CrampJudder[i] - DeltaSeconds * 1.4f, (bFight && CrampLeft[i] > 0.f) ? 0.3f : 0.f);
		Frame.Shift += URYTactileFX::Tremor(T * 1.8f, CrampJudder[i] * 1.6f, static_cast<float>(i) + 1.f) * FVector(0.3f, 1.f, 0.6f);
		Frame.Squeeze[i] = bFight ? FMath::Min(Strain, 1.f) : 0.f;
		// my own shoulders follow the fight a little; everyone else's come from the leaning body
		const FVector Own = bMyView ? FVector(0.f, -TiltNorm * 4.f, 0.f) : FVector::ZeroVector;
		Frame.RightShoulder[i] = ShoulderLocal(i, Body) + Own;
		Frame.LeftShoulder[i] = ShoulderLocal(i, Body, true) + Own;

		// the skin flushes with the effort, goes pale in a cramp and flashes red when the arm gives out
		const bool bTense = bFight && ((BraceMask | SurgeMask) & (1 << i)) != 0;
		const bool bCramp = bFight && CrampLeft[i] > 0.f;
		ArmFlush[i] = FMath::FInterpTo(ArmFlush[i], bCramp ? 0.f : (bTense ? 1.f : 0.45f * FMath::Min(Strain, 1.f)), DeltaSeconds, 2.5f);
		FLinearColor Col = FMath::Lerp(FLinearColor::White, FLinearColor(1.12f, 0.66f, 0.58f), ArmFlush[i]);
		if (bCramp)
		{
			Col = FLinearColor(0.98f, 0.94f, 0.92f);
		}
		if (CrampJudder[i] > 0.55f)
		{
			Col = FMath::Lerp(Col, FLinearColor(1.25f, 0.38f, 0.32f), (CrampJudder[i] - 0.55f) / 0.45f);
		}
		DressArms(i, Body, Col);
	}
	PoseArms(Frame);
	const float Rad = FMath::DegreesToRadians(Frame.Tilt / 90.f * PinDegrees);
	const FVector Clasp = TableTopLocal() + FVector(0.f, -FMath::Sin(Rad) * (ClaspHeight - ElbowLift), ElbowLift + FMath::Cos(Rad) * (ClaspHeight - ElbowLift) + Frame.Bounce) + Frame.Shift;
	LastClaspLocal = Clasp;

	// effort breaths now and then (more often with the strain), never piling up
	StrainTimer -= DeltaSeconds;
	if (bFight && StrainTimer <= 0.f)
	{
		StrainTimer = FMath::FRandRange(0.9f, 1.4f) / (0.8f + 0.6f * Strain);
		URYTactileFX::SoundThrottled(this, StrainThrottle, 0.6f, StrainSound, ERYProcSfx::Strain, GetActorTransform().TransformPosition(Clasp), 0.2f + 0.25f * Strain, FMath::FRandRange(0.85f, 1.05f) + 0.1f * Strain);
	}
}
