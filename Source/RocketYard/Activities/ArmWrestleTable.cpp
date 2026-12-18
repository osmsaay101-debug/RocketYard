#include "Activities/ArmWrestleTable.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Animation/RYRagdoll.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float FightSeconds = 15.f;
	constexpr float MaxPressesPerSecond = 11.f;  // Faster than this is a macro (F5-09: and the grip gives out long before)
	constexpr float PushPerPress = 0.055f;
	constexpr float PushRateSmoothing = 0.4f;    // seconds: how fast the surge meter follows the presses
	constexpr double JoinCooldown = 1.0;         // one join per controller per second
	constexpr float DrawBalance = 0.02f;         // a timeout this close to even is a draw: both stakes go back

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

	UTextRenderComponent* MakeLabel(AActor* Owner, USceneComponent* Parent, const FName Name, const TCHAR* Text, float Size)
	{
		UTextRenderComponent* T = Owner->CreateDefaultSubobject<UTextRenderComponent>(Name);
		T->SetupAttachment(Parent);
		T->SetText(FText::FromString(Text));
		T->SetWorldSize(Size);
		T->SetHorizontalAlignment(EHTA_Center);
		T->SetVerticalAlignment(EVRTA_TextCenter);
		T->SetTextRenderColor(FColor::White);
		T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		return T;
	}

	void SetMeshIf(UStaticMeshComponent* M, UStaticMesh* Slot)
	{
		if (M && Slot && M->GetStaticMesh() != Slot)
		{
			M->SetStaticMesh(Slot);
		}
	}

	void Place(USceneComponent* C, const FVector& Loc, const FVector& SizeCm, const FRotator& Rot = FRotator::ZeroRotator)
	{
		if (C)
		{
			C->SetRelativeLocation(Loc);
			C->SetRelativeRotation(Rot);
			C->SetRelativeScale3D(SizeCm / 100.f);
		}
	}

	void Look(UStaticMeshComponent* M, UMaterialInterface* Slot, const FLinearColor& Color, float Glow = 0.f)
	{
		if (!M)
		{
			return;
		}
		if (Slot)
		{
			M->SetMaterial(0, Slot);
		}
		else
		{
			URYTactileFX::Paint(M, Color, Glow);
		}
	}
}

AArmWrestleTable::AArmWrestleTable()
{
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// G-20: the table and the stools are built from engine shapes so they stand with no art at all; the slots swap
	// the meshes
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* Cube = CubeFinder.Succeeded() ? CubeFinder.Object : nullptr;
	UStaticMesh* Cyl = CylFinder.Succeeded() ? CylFinder.Object : nullptr;

	TableFoot = MakePart(this, RootComponent, TEXT("TableFoot"), Cube, false);
	TablePedestal = MakePart(this, RootComponent, TEXT("TablePedestal"), Cyl, true);
	// The table top keeps the old component name so placed copies and the arm visuals still find it
	TableMesh = MakePart(this, RootComponent, TEXT("TableMesh"), Cube, true);
	for (int32 s = 0; s < 2; ++s)
	{
		// the stools never block a walking body (a player gets up beside one, others walk around the table); they
		// still stop traces and props
		for (UStaticMeshComponent* Part : {
			StoolSeats.Add_GetRef(MakePart(this, RootComponent, *FString::Printf(TEXT("StoolSeat%s"), SideName(s)), Cyl, true)),
			StoolLegs.Add_GetRef(MakePart(this, RootComponent, *FString::Printf(TEXT("StoolLeg%s"), SideName(s)), Cyl, true)),
			StoolFeet.Add_GetRef(MakePart(this, RootComponent, *FString::Printf(TEXT("StoolFoot%s"), SideName(s)), Cyl, true)) })
		{
			Part->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
			Part->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
			Part->SetCanEverAffectNavigation(false);
		}
		Cushions.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("Cushion%s"), SideName(s)), Cyl, false));
		USceneComponent* Anchor = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("Seat%s"), SideName(s)));
		Anchor->SetupAttachment(RootComponent);
		SeatAnchors.Add(Anchor);
		ElbowPads.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("ElbowPad%s"), SideName(s)), Cube, false));
		GripPegs.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("GripPeg%s"), SideName(s)), Cyl, false));
		SeatLabels.Add(MakeLabel(this, RootComponent, *FString::Printf(TEXT("SeatLabel%s"), SideName(s)), SideName(s), 20.f));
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
				TellSide(i, bRefund ? FString::Printf(TEXT("Masa kalkti, $%d bahsin iade edildi."), Stake) : FString(TEXT("Masa kalkti.")), true, true);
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
	PaintPlatform(); // the layout is set in the constructor and OnConstruction (no moving components at play)
	if (URYTactileFX::ShowsCosmetics(this) && GetLevel())
	{
		VisualTick.Table = this;
		VisualTick.RegisterTickFunction(GetLevel());
		VisualTick.AddPrerequisite(this, PrimaryActorTick); // the replicated state of this frame first
	}
}

void AArmWrestleTable::ApplyPlatformLayout()
{
	SetMeshIf(TableMesh, TableTopMesh);
	SetMeshIf(TablePedestal, TableBaseMesh);
	for (int32 s = 0; s < 2; ++s)
	{
		SetMeshIf(StoolSeats.IsValidIndex(s) ? StoolSeats[s].Get() : nullptr, StoolMesh);
		SetMeshIf(StoolLegs.IsValidIndex(s) ? StoolLegs[s].Get() : nullptr, StoolLegMesh);
		SetMeshIf(Cushions.IsValidIndex(s) ? Cushions[s].Get() : nullptr, CushionMesh);
	}

	// G-20: a sit-down table: a heavy foot plate, a thick post, a top long enough for two elbows
	const float Top = TableHeight;
	Place(TableFoot, FVector(0.f, 0.f, 2.f), FVector(58.f, 58.f, 4.f));
	Place(TablePedestal, FVector(0.f, 0.f, (Top - 5.f) * 0.5f), FVector(16.f, 16.f, Top - 5.f));
	Place(TableMesh, FVector(0.f, 0.f, Top - 2.5f), FVector(64.f, 90.f, 5.f));

	const float ElbowX = ForearmLength * 0.55f;
	const float Seat = FMath::Max(SeatHeight, 20.f);
	for (int32 s = 0; s < 2; ++s)
	{
		const float Sign = s == 0 ? -1.f : 1.f;
		const float StoolX = Sign * StoolDistance;
		// a round stool: foot disc, leg, seat board, the side's cushion on top (its top is SeatHeight)
		if (StoolFeet.IsValidIndex(s))
		{
			Place(StoolFeet[s], FVector(StoolX, 0.f, 1.5f), FVector(34.f, 34.f, 3.f));
		}
		if (StoolLegs.IsValidIndex(s))
		{
			Place(StoolLegs[s], FVector(StoolX, 0.f, (Seat - 9.f) * 0.5f), FVector(9.f, 9.f, Seat - 9.f));
		}
		if (StoolSeats.IsValidIndex(s))
		{
			Place(StoolSeats[s], FVector(StoolX, 0.f, Seat - 6.5f), FVector(38.f, 38.f, 5.f));
		}
		if (Cushions.IsValidIndex(s))
		{
			Place(Cushions[s], FVector(StoolX, 0.f, Seat - 2.f), FVector(34.f, 34.f, 4.f));
		}
		if (SeatAnchors.IsValidIndex(s) && SeatAnchors[s])
		{
			// the seated capsule's bottom (the feet's floor), facing the other side: A looks +X, B looks -X
			SeatAnchors[s]->SetRelativeLocation(SideSeatLocal(s));
			SeatAnchors[s]->SetRelativeRotation(FRotator(0.f, s == 0 ? 0.f : 180.f, 0.f));
		}
		if (ElbowPads.IsValidIndex(s))
		{
			Place(ElbowPads[s], FVector(Sign * ElbowX, 0.f, Top + 1.f), FVector(20.f, 20.f, 2.f));
		}
		if (GripPegs.IsValidIndex(s))
		{
			// the free hand's peg on each player's left (A faces +X: left is -Y; B faces -X: left is +Y)
			Place(GripPegs[s], FVector(Sign * 12.f, s == 0 ? -38.f : 38.f, Top + 8.f), FVector(4.f, 4.f, 16.f));
		}
		// "A" / "B" flat on the cushion, readable from behind the stool (where one walks up to sit)
		if (SeatLabels.IsValidIndex(s) && SeatLabels[s])
		{
			SeatLabels[s]->SetRelativeLocation(FVector(StoolX, 0.f, Seat + 0.4f));
			SeatLabels[s]->SetRelativeRotation(FRotator(90.f, s == 0 ? 180.f : 0.f, 0.f));
		}
	}
	if (InteractBox)
	{
		InteractBox->SetRelativeLocation(FVector(0.f, 0.f, 60.f));
		InteractBox->SetBoxExtent(FVector(StoolDistance + 24.f, 50.f, 60.f));
	}
}

void AArmWrestleTable::PaintPlatform()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	Look(TableFoot, TableMaterial, FLinearColor(0.20f, 0.20f, 0.22f));
	Look(TablePedestal, TableMaterial, FLinearColor(0.24f, 0.24f, 0.26f));
	Look(TableMesh, TableMaterial, FLinearColor(0.42f, 0.28f, 0.16f));
	for (int32 s = 0; s < 2; ++s)
	{
		UMaterialInterface* SideMat = s == 0 ? SideAMaterial.Get() : SideBMaterial.Get();
		const FLinearColor Col = s == 0 ? SideAColor : SideBColor;
		if (StoolSeats.IsValidIndex(s))
		{
			Look(StoolSeats[s], StoolMaterial, FLinearColor(0.36f, 0.24f, 0.14f));
		}
		if (StoolLegs.IsValidIndex(s))
		{
			Look(StoolLegs[s], StoolMaterial, FLinearColor(0.22f, 0.22f, 0.24f));
		}
		if (StoolFeet.IsValidIndex(s))
		{
			Look(StoolFeet[s], StoolMaterial, FLinearColor(0.20f, 0.20f, 0.22f));
		}
		if (Cushions.IsValidIndex(s))
		{
			Look(Cushions[s], SideMat, Col, 0.3f); // readable in the night yard too
		}
		if (ElbowPads.IsValidIndex(s))
		{
			Look(ElbowPads[s], SideMat, Col);
		}
		if (GripPegs.IsValidIndex(s))
		{
			Look(GripPegs[s], nullptr, FLinearColor(0.6f, 0.6f, 0.62f));
		}
		if (SeatLabels.IsValidIndex(s) && SeatLabels[s])
		{
			SeatLabels[s]->SetTextRenderColor(FColor::White);
		}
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
	// knee room) the join is refused. Seated bodies have no collision: they never block this.
	const float Radius = Prisoner->GetCapsuleComponent() ? Prisoner->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ArmWrestleSeat), false, Prisoner);
	Params.AddIgnoredActor(this);
	const FVector SeatAt = Seat->GetComponentLocation() + FVector(0.f, 0.f, HalfHeight);
	if (World->OverlapAnyTestByObjectType(SeatAt, FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn),
		FCollisionShape::MakeCapsule(Radius * 0.8f, HalfHeight * 0.8f), Params))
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
	// nowhere fits around the table: up on the stool's own spot, raised until the standing capsule fits
	const FVector Stool = GetSideStoolLocation(Side);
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
		Tell(Player, TEXT("Bilek guresi masasina yaklasmalisin veya sok halindesin."));
		return;
	}
	if (IndexOf(Prisoner) != INDEX_NONE)
	{
		Tell(Player, TEXT("Zaten bilek guresi masasindasin."));
		return;
	}
	if (State == EArmWrestleState::Fight || State == EArmWrestleState::Over)
	{
		Tell(Player, TEXT("Masada mac var, bitmesini bekle."));
		return;
	}
	if (Prisoner->IsSeated())
	{
		Tell(Player, TEXT("Once oturdugun yerden kalk."));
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
			LeaveSide(i, TEXT("Masadan ayrildigin icin bekleme iptal oldu"));
		}
	}
	const int32 Side = PickSide(Prisoner);
	if (Side == INDEX_NONE)
	{
		Tell(Player, TEXT("Iki taraf da dolu."));
		return;
	}
	const UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (!Stash || Stash->PersonalBlackMarketCoins < Stake)
	{
		Tell(Player, FString::Printf(TEXT("Bilek guresi bahsi $%d. Cebinde yok."), Stake));
		return;
	}
	LastJoinTime.Add(Player, Now);
	if (!PlaceAtSide(Prisoner, Side))
	{
		Tell(Player, TEXT("Tabure dolu: taburenin yaninda biri duruyor."));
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
	LastLegacyPressTime[Side] = -10.0;
	Prisoner->ReceiveControllerChangedDelegate.AddUniqueDynamic(this, &AArmWrestleTable::OnContestantControllerChanged);

	// G-15: the hands meet on the table in first person; the old screen only without a tactile component
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player);
	if (!Tactile || !Tactile->ServerBeginSession(this))
	{
		Player->Client_OpenMiniGame(this);
	}
	if (OccupiedMask != 3 || !TryStartFight())
	{
		if (OccupiedMask != 0)
		{
			State = EArmWrestleState::Waiting;
			SecondsLeft = 0.f;
		}
		if (IndexOf(Prisoner) != INDEX_NONE && State == EArmWrestleState::Waiting)
		{
			Tell(Player, FString::Printf(TEXT("%s tarafindasin. Rakip bekleniyor; $%d bahis mac baslayinca alinir."), SideName(Side), Stake));
		}
	}
	ForceNetUpdate();
}

bool AArmWrestleTable::TryStartFight()
{
	// both stakes go in together, each checked by the server; a side that cannot pay any more is freed and the
	// other keeps waiting
	bool bCanPay[2] = { false, false };
	for (int32 i = 0; i < 2; ++i)
	{
		const ACH_Prisoner* P = GetSidePrisoner(i);
		const UCOMP_PrisonerStash* Stash = P ? P->GetStashComponent() : nullptr;
		bCanPay[i] = Stash && Stash->PersonalBlackMarketCoins >= Stake;
	}
	if (!bCanPay[0] || !bCanPay[1])
	{
		for (int32 i = 0; i < 2; ++i)
		{
			if (!bCanPay[i])
			{
				TellSide(i, FString::Printf(TEXT("Bilek guresi bahsi $%d. Cebinde yok."), Stake), false, true);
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
	SecondsLeft = FightSeconds;
	Balance = 0.f;
	LastWinner = -1;
	BraceMask = 0;
	SurgeMask = 0;
	LocalCounterTime = -10.0;
	for (int32 i = 0; i < 2; ++i)
	{
		PendingPresses[i] = 0.f;
		Grip[i] = 1.f;
		CrampLeft[i] = 0.f;
		PushRate[i] = 0.f;
		SurgeEndTime[i] = -10.0;
		bBracedThroughSurge[i] = false;
		if (ACH_Prisoner* P = GetSidePrisoner(i))
		{
			Tell(Cast<APC_PrisonerController>(P->GetController()),
				FString::Printf(TEXT("Mac basladi! Rakibin: %s"), *NameOf(GetSidePrisoner(1 - i))), ENotifySeverity::Success);
		}
	}

	// The yard guard cannot resist watching
	if (AAI_GuardPatrol* Guard = AAI_GuardPatrol::FindNearest(GetWorld(), GetActorLocation(), 2500.f))
	{
		Guard->DirectToLocation(GetActorLocation() - GetActorRightVector() * 260.f, FightSeconds, GetActorLocation(), EGuardAct::Watch);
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

void AArmWrestleTable::TellSide(int32 Idx, const FString& Message, bool bGood, bool bFeedback)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(SideController[Idx].Get());
	if (!Player)
	{
		const ACH_Prisoner* P = GetSidePrisoner(Idx);
		Player = P ? Cast<APC_PrisonerController>(P->GetController()) : nullptr;
	}
	if (!Player)
	{
		return; // gone: the money still lands in their record (PayOut)
	}
	if (bFeedback)
	{
		Player->Client_MiniGameFeedback(Message, bGood, true);
	}
	else
	{
		Tell(Player, Message, bGood ? ENotifySeverity::Success : ENotifySeverity::Info);
	}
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
	PendingPresses[Idx] = 0.f;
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
	TellSide(Idx, FString::Printf(TEXT("%s. Bahis alinmamisti."), Why), true, true);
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
		LeaveSide(Idx, TEXT("Bedenini biraktin"));
	}
}

void AArmWrestleTable::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	// Who: the side is the server's record for this controller. The old screen's RPC only counts for a player with
	// no tactile component (presses then go one at a time, rate-limited per side); a tactile player presses LMB.
	int32 Idx = IndexOf(GetPrisoner(Player));
	if (Idx == INDEX_NONE)
	{
		Idx = SideOfController(Player);
	}
	if (Idx == INDEX_NONE)
	{
		return;
	}
	if (Value < 0)
	{
		LeaveSide(Idx, TEXT("Bilek guresinden kalktin"));
		return;
	}
	if (State == EArmWrestleState::Over)
	{
		return; // the result is in: nothing changes it
	}
	if (State != EArmWrestleState::Fight || Value == 0)
	{
		return;
	}
	const ACH_Prisoner* Prisoner = GetSidePrisoner(Idx);
	if (!Prisoner || Prisoner->GetTactileComponent())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now - LastLegacyPressTime[Idx] < 1.0 / MaxPressesPerSecond)
	{
		return;
	}
	LastLegacyPressTime[Idx] = Now;
	AddPress(Idx, 1.f);
}

void AArmWrestleTable::AddPress(int32 Idx, float Presses)
{
	if (Idx >= 0 && Idx < 2 && State == EArmWrestleState::Fight)
	{
		PendingPresses[Idx] = FMath::Min(PendingPresses[Idx] + Presses, MaxPressesPerSecond);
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
				LeaveSide(i, Gone && Gone->IsTased() ? TEXT("Soklandigin icin bekleme iptal oldu") : TEXT("Masadan uzaklastigin icin bekleme iptal oldu"));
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

	// F5-09: every press spends grip and a tired arm pushes weaker. Run the grip out and the arm cramps and slips
	// back, so hammering the key (or a macro at 20/s) loses to a steady, human pace of about 6-8 presses a second.
	// G-15: who braces (RMB held on their own tactile session)
	uint8 NewBrace = 0;
	for (int32 i = 0; i < 2; ++i)
	{
		const ACH_Prisoner* C = GetSidePrisoner(i);
		const URYTactileComponent* T = C ? C->GetTactileComponent() : nullptr;
		if (T && T->GetActiveStation() == this && T->IsAltHeld())
		{
			NewBrace |= 1 << i;
		}
	}
	BraceMask = NewBrace;

	const float Alpha = 1.f - FMath::Exp(-DeltaSeconds / PushRateSmoothing);
	float Push[2] = { 0.f, 0.f };
	for (int32 i = 0; i < 2; ++i)
	{
		float Presses = FMath::Min(PendingPresses[i], MaxPressesPerSecond * DeltaSeconds);
		PendingPresses[i] -= Presses;
		if (BraceMask & (1 << i))
		{
			// both hands set: no push, and holding on costs grip
			Presses = 0.f;
			Grip[i] -= BraceGripPerSecond * DeltaSeconds;
		}
		if (CrampLeft[i] > 0.f)
		{
			CrampLeft[i] = FMath::Max(0.f, CrampLeft[i] - DeltaSeconds);
			Presses = 0.f;
			PendingPresses[i] = 0.f;
		}
		// G-17: how hard this side is pushing right now (presses a second, smoothed): the surge meter
		PushRate[i] += (Presses / FMath::Max(DeltaSeconds, 0.001f) - PushRate[i]) * Alpha;
		Grip[i] = FMath::Min(1.f, Grip[i] + GripRecoverPerSecond * DeltaSeconds);
		Push[i] = Presses * (MinGripStrength + (1.f - MinGripStrength) * Grip[i]);
		Grip[i] -= Presses * GripCostPerPress;
		if (Grip[i] <= 0.f)
		{
			Grip[i] = 0.f;
			CrampLeft[i] = CrampSeconds;
			Balance += i == 0 ? -CrampSlip : CrampSlip;
			if (ACH_Prisoner* P = GetSidePrisoner(i))
			{
				Tell(Cast<APC_PrisonerController>(P->GetController()), TEXT("KOLUN KRAMP GIRDI! Cok hizli bastin, kolun kaydi. Duzenli bas."));
			}
		}
	}

	// G-17: a side pushing hard is surging; whoever braces through the other's surge may counter right after it
	const double Now = GetWorld()->GetTimeSeconds();
	uint8 NewSurge = 0;
	for (int32 i = 0; i < 2; ++i)
	{
		const int32 Opp = 1 - i;
		const bool bWas = (SurgeMask & (1 << i)) != 0;
		const bool bNow = CrampLeft[i] <= 0.f && PushRate[i] >= (bWas ? SurgeOffRate : SurgeOnRate);
		if (bNow && !bWas)
		{
			bBracedThroughSurge[Opp] = false; // a fresh wave: brace through this one
		}
		if (bNow && (BraceMask & (1 << Opp)))
		{
			bBracedThroughSurge[Opp] = true;
		}
		if (bWas && !bNow)
		{
			SurgeEndTime[i] = Now;
		}
		NewSurge |= bNow ? (1 << i) : 0;
	}
	SurgeMask = NewSurge;

	const float Against0 = (BraceMask & 1) ? BraceFactor : 1.f;
	const float Against1 = (BraceMask & 2) ? BraceFactor : 1.f;
	Balance = FMath::Clamp(Balance + (Push[0] * Against1 - Push[1] * Against0) * PushPerPress, -1.f, 1.f);
	if (FMath::Abs(Balance) >= 1.f)
	{
		Finish(Balance > 0.f ? 0 : 1);
	}
	else if (SecondsLeft <= 0.f)
	{
		Finish(FMath::Abs(Balance) < DrawBalance ? -1 : (Balance > 0.f ? 0 : 1));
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
	State = EArmWrestleState::Over;
	const bool bPay = bStakesIn;
	bStakesIn = false;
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
			Msg = FString::Printf(TEXT("Berabere! $%d bahsin iade edildi."), Stake);
			bGood = true;
		}
		else if (i == WinnerIdx)
		{
			if (bPay)
			{
				PayOut(i, Stake * 2);
			}
			Msg = bForfeit ? FString::Printf(TEXT("Rakibin masayi birakti, kazandin! +$%d"), Stake * 2)
				: FString::Printf(TEXT("BILEGI BUKTUN! +$%d"), Stake * 2);
			bGood = true;
		}
		else
		{
			Msg = bForfeit ? FString::Printf(TEXT("Masayi biraktin, bahsi rakibin aldi. -$%d"), Stake)
				: FString::Printf(TEXT("%s kazandi. -$%d"), *NameOf(GetSidePrisoner(1 - i)), Stake);
		}
		TellSide(i, Msg, bGood, true);
	}
	LastWinner = static_cast<int8>(FMath::Clamp(WinnerIdx, -1, 1));
	BraceMask = 0;
	SurgeMask = 0;
	if (bForfeit)
	{
		ClearTable();
		return;
	}
	// the pinned hands and "Kazandin!" stay for a moment; then both step back
	SecondsLeft = OverSeconds;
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
	BraceMask = 0;
	SurgeMask = 0;
	OccupiedMask = 0;
	Contestants.Init(nullptr, 2);
	ForceNetUpdate();
}

FText AArmWrestleTable::GetInteractPrompt_Implementation() const
{
	switch (State)
	{
	case EArmWrestleState::Waiting:
		return FText::FromString(FString::Printf(TEXT("[E] Rakip Ol - Bilek Guresi ($%d)"), Stake));
	case EArmWrestleState::Fight:
	case EArmWrestleState::Over:
		return FText::FromString(TEXT("Bilek Guresi Suruyor"));
	default:
		return FText::FromString(FString::Printf(TEXT("[E] Bilek Guresi - Tabureye Otur ($%d)"), Stake));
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
	return FText::FromString(TEXT("[Sol Tik] duzenli bas: it  |  [Sag Tik] basili: diren (rakip yuklenince)  |  [E] Birak"));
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
	if (Idx == INDEX_NONE || State != EArmWrestleState::Fight)
	{
		return; // waiting for the other hand (or the result is in): presses do nothing
	}
	const int32 Opp = 1 - Idx;
	const double Now = GetWorld()->GetTimeSeconds();
	const URYTactileComponent* T = Prisoner->GetTactileComponent();
	const bool bStillBracing = T && T->IsAltHeld();
	if (bBracedThroughSurge[Idx] && !bStillBracing && !(SurgeMask & (1 << Opp)) && Now - SurgeEndTime[Opp] <= CounterWindowSeconds)
	{
		// held on through the opponent's wave and struck as it ended
		bBracedThroughSurge[Idx] = false;
		PendingPresses[Idx] = FMath::Min(PendingPresses[Idx] + CounterPresses, MaxPressesPerSecond);
		LastCounterSide = static_cast<uint8>(Idx);
		++Counters;
		OnRep_Counters();
		Tell(PC, TEXT("KARSI HAMLE! Rakibin yuklenmesini karsilayip bastirdin."), ENotifySeverity::Success);
		return;
	}
	AddPress(Idx, 1.f); // the tactile component already checked owner, range and pace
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
		LeaveSide(Idx, Reason == ERYTactileEndReason::Cancelled ? TEXT("Bilek guresinden kalktin") : TEXT("Masadan ayrildin"));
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
	const bool bFight = State == EArmWrestleState::Fight;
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
		const float Streak = static_cast<float>(FMath::Min(LocalStreak, 14));
		const bool bSurging = (SurgeMask & (1 << Me)) != 0;
		// impact: the view drives into the table, the hands give a little towards my side
		URYTactileFX::CameraKick(Prisoner, FVector(1.4f + 0.06f * Streak, 0.f, -0.5f), FRotator(-0.6f - 0.03f * Streak, 0.f, (LocalStreak & 1) ? 0.35f : -0.35f));
		NudgeSpring.Kick(WinSign(Me) * (55.f + 3.f * Streak));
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
	return GetActorTransform().TransformPosition(LastClaspLocal.IsZero() ? TableTopLocal() + FVector(0.f, 0.f, ForearmLength) : LastClaspLocal);
}

FString AArmWrestleTable::GetLocalCountdown() const
{
	if (State != EArmWrestleState::Fight || !GetWorld())
	{
		return FString();
	}
	const double T = GetWorld()->GetTimeSeconds() - LocalFightStartTime;
	if (T < 0.0 || T >= 1.35)
	{
		return FString();
	}
	static const TCHAR* Steps[] = { TEXT("3"), TEXT("2"), TEXT("1"), TEXT("BASTIR!") };
	return Steps[FMath::Clamp(FMath::FloorToInt(T / 0.3), 0, 3)];
}

bool AArmWrestleTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	// Owning client: replicated table state and this machine's clock only
	const int32 Me = IndexOf(Local);
	const int32 Opp = Me == INDEX_NONE ? INDEX_NONE : 1 - Me;
	Out.Title = INVTEXT("BILEK GURESI");
	Out.bPanelAside = true; // G-19: the hands fill the lower middle of the view
	const bool bFight = State == EArmWrestleState::Fight;
	const bool bOver = State == EArmWrestleState::Over;
	const bool bOppHere = Opp != INDEX_NONE && (OccupiedMask & (1 << Opp)) != 0;

	if (!bFight && !bOver)
	{
		Out.Subtitle = INVTEXT("Rakip bekleniyor...");
		Out.Status = FText::FromString(FString::Printf(TEXT("%s tarafindasin - bahis $%d, mac baslayinca alinir"), Me == INDEX_NONE ? TEXT("?") : SideName(Me), Stake));
		Out.StatusTone = ERYTactileHudTone::Neutral;
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Birak"), true));
		return true;
	}

	Out.Subtitle = bOppHere ? FText::FromString(FString::Printf(TEXT("Rakip: %s"), *NameOf(GetSidePrisoner(Opp)))) : INVTEXT("Rakip");
	Out.Progress = bFight ? FMath::Clamp(SecondsLeft / FightSeconds, 0.f, 1.f) : 0.f;
	Out.ProgressText = bFight ? FText::FromString(FString::Printf(TEXT("%d sn"), FMath::CeilToInt(SecondsLeft))) : INVTEXT("Bitti");

	const float Mine = GetBalanceFor(Local);
	FRYTactileHudMeter BalanceMeter;
	BalanceMeter.Label = INVTEXT("SEN  -  RAKIP");
	BalanceMeter.Value = FMath::Clamp(0.5f + 0.5f * Mine, 0.f, 1.f);
	BalanceMeter.ZoneMin = 0.5f;
	BalanceMeter.ZoneMax = 1.f;
	BalanceMeter.Tone = Mine > 0.1f ? ERYTactileHudTone::Good : (Mine < -0.1f ? ERYTactileHudTone::Bad : ERYTactileHudTone::Neutral);
	BalanceMeter.ValueText = Mine > 0.1f ? INVTEXT("Ondesin") : (Mine < -0.1f ? INVTEXT("Geridesin") : INVTEXT("Esit"));
	Out.Meters.Add(BalanceMeter);

	const bool bCramped = Me != INDEX_NONE && CrampLeft[Me] > 0.f;
	const float MyGrip = Me != INDEX_NONE ? Grip[Me] : 1.f;
	FRYTactileHudMeter GripMeter;
	GripMeter.Label = INVTEXT("KAVRAMA");
	GripMeter.Value = FMath::Clamp(MyGrip, 0.f, 1.f);
	GripMeter.ZoneMin = 0.35f;
	GripMeter.ZoneMax = 1.f;
	GripMeter.Tone = bCramped ? ERYTactileHudTone::Bad : (MyGrip < 0.35f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good);
	GripMeter.ValueText = bCramped ? INVTEXT("KRAMP") : FText::FromString(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(MyGrip * 100.f)));
	Out.Meters.Add(GripMeter);

	const bool bOppSurge = Opp != INDEX_NONE && (SurgeMask & (1 << Opp)) != 0;
	const bool bMeBrace = Me != INDEX_NONE && (BraceMask & (1 << Me)) != 0;
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (bOver)
	{
		const bool bWon = Me != INDEX_NONE && LastWinner == Me;
		Out.Status = LastWinner < 0 ? INVTEXT("Berabere!") : (bWon ? INVTEXT("Kazandin!") : INVTEXT("Kaybettin"));
		Out.StatusTone = LastWinner < 0 ? ERYTactileHudTone::Neutral : (bWon ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad);
	}
	else if (const FString Count = GetLocalCountdown(); !Count.IsEmpty())
	{
		// G-19: the hands lock: 3-2-1 knocks on this machine's clock (the presses count from the start, as before)
		Out.Status = FText::FromString(Count);
		Out.StatusTone = Count.Len() > 1 ? ERYTactileHudTone::Good : ERYTactileHudTone::Warn;
	}
	else if (bCramped)
	{
		Out.Status = INVTEXT("Kramp! Kolun kaydi, bekle...");
		Out.StatusTone = ERYTactileHudTone::Bad;
	}
	else if (Now - LocalCounterTime < 1.2)
	{
		const bool bMine = Me != INDEX_NONE && LastCounterSide == Me;
		Out.Status = bMine ? INVTEXT("Karsi hamle!") : INVTEXT("Rakip karsi hamle yapti!");
		Out.StatusTone = bMine ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
	}
	else if (bOppSurge)
	{
		Out.Status = bMeBrace ? INVTEXT("Diren! Bitince bastir") : INVTEXT("Rakip yukleniyor - Sag Tik ile diren");
		Out.StatusTone = ERYTactileHudTone::Warn;
	}
	else if (MyGrip < 0.35f)
	{
		Out.Status = INVTEXT("Yavasla, kavraman bitiyor");
		Out.StatusTone = ERYTactileHudTone::Warn;
	}
	else if (Mine > 0.5f)
	{
		Out.Status = INVTEXT("Bastir, az kaldi!");
		Out.StatusTone = ERYTactileHudTone::Good;
	}
	else if (Mine < -0.5f)
	{
		Out.Status = INVTEXT("Dayan!");
		Out.StatusTone = ERYTactileHudTone::Bad;
	}

	Out.Controls.Add(FRYTactileHudControl(INVTEXT("LMB"), INVTEXT("It"), bFight && !bCramped && !bOppSurge));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("RMB"), INVTEXT("Diren (basili)"), bFight && bOppSurge));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Birak")));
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
	float Top = TableHeight;
	if (TableMesh && TableMesh->GetStaticMesh())
	{
		const FBox B = TableMesh->GetStaticMesh()->GetBoundingBox();
		// the layout's place (not the drawn bounce) so the arms do not feed back on the shake
		Top = (B.Max.Z * TableMesh->GetRelativeScale3D().Z) + (TableHeight - 2.5f);
	}
	return FVector(0.f, 0.f, Top);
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

void AArmWrestleTable::BuildArmParts()
{
	UStaticMesh* Cube = ForearmMesh ? ForearmMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* Cyl = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	const FLinearColor Skin(0.86f, 0.62f, 0.46f);
	auto Make = [this](const FString& Name, UStaticMesh* Mesh, const FLinearColor& Col, float Glow, TArray<TObjectPtr<UMaterialInstanceDynamic>>* Mids)
	{
		UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(this, *Name);
		M->SetStaticMesh(Mesh);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->SetCanEverAffectNavigation(false);
		M->SetupAttachment(RootComponent);
		M->RegisterComponent();
		M->SetVisibility(false);
		UMaterialInstanceDynamic* Mid = URYTactileFX::Paint(M, Col, Glow); // lit skin shows its shape; the bands glow
		if (Mids)
		{
			Mids->Add(Mid);
		}
		return M;
	};
	// 0, 1 forearms (side A from -X, B from +X); 2 the interlocked fingers (the waiting open hand); 3, 4 the side's
	// wristband (side colours). The names and order are the G-17 tests'.
	for (int32 i = 0; i < 5; ++i)
	{
		const FLinearColor Col = i == 3 ? SideAColor : (i == 4 ? SideBColor : Skin);
		ArmParts.Add(Make(FString::Printf(TEXT("ArmPart%d"), i), i == 2 ? Ball : (i < 2 ? Cube : Cyl), Col, i >= 3 ? 0.6f : 0.f, &ArmMids));
	}
	// per side: upper arm, jumpsuit sleeve, elbow, hand (fist), thumb
	const FLinearColor Suit(0.92f, 0.40f, 0.10f);
	for (int32 s = 0; s < 2; ++s)
	{
		const FString Side = s == 0 ? TEXT("A") : TEXT("B");
		LimbParts.Add(Make(TEXT("LimbUpper") + Side, Cyl, Skin, 0.f, &LimbMids));
		LimbParts.Add(Make(TEXT("LimbSleeve") + Side, Cyl, Suit, 0.f, &LimbMids));
		LimbParts.Add(Make(TEXT("LimbElbow") + Side, Ball, Skin, 0.f, &LimbMids));
		LimbParts.Add(Make(TEXT("LimbHand") + Side, Ball, Skin, 0.f, &LimbMids));
		LimbParts.Add(Make(TEXT("LimbThumb") + Side, Ball, Skin, 0.f, &LimbMids));
	}
	// per side: the free arm holding the grip peg (upper arm, sleeve, forearm, fist)
	for (int32 s = 0; s < 2; ++s)
	{
		const FString Side = s == 0 ? TEXT("A") : TEXT("B");
		FreeParts.Add(Make(TEXT("FreeUpper") + Side, Cyl, Skin, 0.f, nullptr));
		FreeParts.Add(Make(TEXT("FreeSleeve") + Side, Cyl, Suit, 0.f, nullptr));
		FreeParts.Add(Make(TEXT("FreeFore") + Side, Cyl, Skin, 0.f, nullptr));
		FreeParts.Add(Make(TEXT("FreeFist") + Side, Ball, Skin, 0.f, nullptr));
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
	const FTransform& TM = GetActorTransform();
	const float Sign = Side == 0 ? -1.f : 1.f;
	// a guess from the side's stool (A faces +X: right is +Y; B faces -X: right is -Y)
	const float RightY = Side == 0 ? 18.f : -18.f;
	const FVector Guess(Sign * (StoolDistance - 16.f), bLeft ? -RightY : RightY, SeatHeight + 50.f);
	if (!IsValid(P))
	{
		return Guess;
	}
	FVector World = FVector::ZeroVector;
	bool bFound = false;
	if (P->IsLocallyControlled() && !P->IsThirdPerson())
	{
		// my own arms in first person: they come out of the bottom corners of my view
		if (const APlayerController* PC = Cast<APlayerController>(P->GetController()); PC && PC->PlayerCameraManager)
		{
			const FVector CamLoc = PC->PlayerCameraManager->GetCameraLocation();
			const FRotator CamRot = PC->PlayerCameraManager->GetCameraRotation();
			World = CamLoc + CamRot.RotateVector(FVector(6.f, bLeft ? -19.f : 19.f, -28.f));
			bFound = true;
		}
	}
	else if (const USkeletalMeshComponent* M = P->GetMesh())
	{
		const FName Bone = bLeft ? LeftArmBone : RightArmBone;
		if (M->GetBoneIndex(Bone) != INDEX_NONE)
		{
			World = M->GetBoneLocation(Bone);
			bFound = true;
		}
	}
	return bFound ? TM.InverseTransformPosition(World) : Guess;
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
		const double Elapsed = FMath::Max(0.0, static_cast<double>(FightSeconds - SecondsLeft));
		bSawFightStart = Elapsed < 0.6;
		LocalFightStartTime = Now - (bSawFightStart ? 0.0 : Elapsed);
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
		const int32 Step = FMath::FloorToInt(static_cast<float>(Now - LocalFightStartTime) / 0.3f);
		if (Step != CountdownStep && Step >= 0 && Step <= 3)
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
			const FVector Elbow = GetActorTransform().TransformPosition(TableTopLocal() + FVector(Sign * ForearmLength * 0.55f, 0.f, 6.f));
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
		for (UStaticMeshComponent* Part : ArmParts)
		{
			if (Part)
			{
				Part->SetVisibility(false);
			}
		}
		for (UStaticMeshComponent* Part : LimbParts)
		{
			if (Part)
			{
				Part->SetVisibility(false);
			}
		}
		for (UStaticMeshComponent* Part : FreeParts)
		{
			if (Part)
			{
				Part->SetVisibility(false);
			}
		}
		ApplyBounce(0.f);
		return;
	}
	if (ArmParts.Num() == 0)
	{
		BuildArmParts();
	}
	if (ArmParts.Num() < 5 || LimbParts.Num() < 10 || FreeParts.Num() < 8)
	{
		return;
	}

	// Waiting: only the waiting side's arm stands on its elbow pad; a match: both, hands clasped in the middle
	const bool bBoth = State == EArmWrestleState::Fight || State == EArmWrestleState::Over;
	const bool bFight = State == EArmWrestleState::Fight;
	const bool bSideShown[2] = { bBoth || (OccupiedMask & 1) != 0, bBoth || (OccupiedMask & 2) != 0 };
	for (int32 i = 0; i < ArmParts.Num(); ++i)
	{
		if (ArmParts[i])
		{
			// parts 0 / 3 belong to side A, 1 / 4 to side B, 2 (the fists) to whoever is there
			const bool bVisible = i == 2 ? (bSideShown[0] || bSideShown[1]) : bSideShown[(i == 1 || i == 4) ? 1 : 0];
			ArmParts[i]->SetVisibility(bVisible);
		}
	}
	for (int32 i = 0; i < LimbParts.Num(); ++i)
	{
		if (LimbParts[i])
		{
			const int32 s = i / 5;
			const int32 Kind = i % 5; // 3 hand, 4 thumb: only when the hands are clasped
			LimbParts[i]->SetVisibility(bSideShown[s] && (Kind < 3 || bBoth));
		}
	}

	// the bodies: all restores first, then the poses (a side swap or a player from another table is given back
	// before it is posed again)
	ACH_Prisoner* SideBody[2] = { nullptr, nullptr };
	for (int32 s = 0; s < 2; ++s)
	{
		SideBody[s] = bSideShown[s] && (OccupiedMask & (1 << s)) ? GetSidePrisoner(s) : nullptr;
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
	else if (State == EArmWrestleState::Over && LastWinner >= 0)
	{
		Target = WinSign(LastWinner) * 90.f;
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
		const bool bSlam = State == EArmWrestleState::Over && LastWinner >= 0;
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

	// ---- the geometry (table space); the drawn top bounces, the real one (collision) stays
	const float Bounce = TableShake.Value;
	ApplyBounce(Bounce);
	const FVector Top = TableTopLocal() + FVector(0.f, 0.f, 4.f + Bounce);
	const float ElbowX = ForearmLength * 0.55f;
	const float Rad = FMath::DegreesToRadians(Tilt);
	// the clasp turns about the line between the elbows: + tilt goes to -Y (side A's left), as right hands pin
	const FVector ClaspUp(0.f, -FMath::Sin(Rad), FMath::Cos(Rad));
	FVector Clasp = Top + ClaspUp * ForearmLength + FVector(0.f, Shiver.Y, Shiver.Z * 0.5f);
	const int32 Waiting = (OccupiedMask & 1) ? 0 : 1;
	if (!bBoth)
	{
		// one arm up on its pad, the open hand waiting for another to take it (a slow, inviting sway)
		Clasp = Top + FVector(Waiting == 0 ? -ElbowX + 6.f : ElbowX - 6.f, FMath::Sin(T * 1.7f) * 2.f, ForearmLength);
	}
	LastClaspLocal = Clasp;

	const FLinearColor Skin(0.86f, 0.62f, 0.46f);
	for (int32 i = 0; i < 2; ++i)
	{
		const float Sign = i == 0 ? -1.f : 1.f;
		const int32 L = i * 5;
		const int32 F = i * 4;
		ACH_Prisoner* Body = SideBody[i];
		// the free arm: drawn where the body's own left arm is hidden, or for me in first person (my body is not drawn)
		const bool bMyView = Body && Body->IsLocallyControlled() && !Body->IsThirdPerson();
		const bool bFree = bSideShown[i] && Body && (bMyView || HiddenBones[i].Contains(LeftArmBone));
		for (int32 k = 0; k < 4; ++k)
		{
			if (FreeParts[F + k])
			{
				FreeParts[F + k]->SetVisibility(bFree);
			}
		}
		if (!bSideShown[i])
		{
			continue;
		}
		CrampJudder[i] = FMath::Max(CrampJudder[i] - DeltaSeconds * 1.4f, (bFight && CrampLeft[i] > 0.f) ? 0.3f : 0.f);
		const FVector Judder = URYTactileFX::Tremor(T * 1.8f, CrampJudder[i] * 2.4f, static_cast<float>(i) + 1.f);
		const FVector Elbow = Top + FVector(Sign * ElbowX, 0.f, 0.f) + Judder * FVector(0.4f, 1.f, 0.6f);
		// each hand sits a little towards its own side of the clasp; the wrist a hand's length down the arm
		const FVector HandC = bBoth ? Clasp + FVector(Sign * 3.2f, 0.f, 0.f) : Clasp;
		const FVector Dir = (HandC - Elbow).GetSafeNormal();
		const FVector Wrist = HandC - Dir * 6.f;
		const float ForeLen = FVector::Dist(Elbow, Wrist);

		const FRotator AlongArm = FRotationMatrix::MakeFromZX(Dir, FVector(0.f, 1.f, 0.f)).Rotator();
		if (UStaticMeshComponent* Fore = ArmParts[i])
		{
			Fore->SetRelativeLocationAndRotation((Elbow + Wrist) * 0.5f, AlongArm);
			Fore->SetRelativeScale3D(FVector(7.6f, 7.0f, ForeLen) / 100.f);
		}
		if (UStaticMeshComponent* Band = ArmParts[3 + i])
		{
			Band->SetRelativeLocationAndRotation(Wrist - Dir * 2.5f, AlongArm);
			Band->SetRelativeScale3D(FVector(8.8f, 8.3f, 4.5f) / 100.f);
		}

		// the upper arm runs from the right shoulder (the body's bone, or my camera in first person) to the elbow
		const FVector Shoulder = ShoulderLocal(i, Body);
		FVector Upper = Elbow - Shoulder;
		const float UpperLen = FMath::Clamp(Upper.Size(), 10.f, 95.f);
		Upper = Upper.GetSafeNormal() * UpperLen;
		const FVector UpperFrom = Elbow - Upper;
		const FRotator AlongUpper = FRotationMatrix::MakeFromZX(Upper.GetSafeNormal(), FVector(0.f, 0.f, 1.f)).Rotator();
		if (LimbParts[L] && LimbParts[L + 1] && LimbParts[L + 2] && LimbParts[L + 3] && LimbParts[L + 4])
		{
			LimbParts[L]->SetRelativeLocationAndRotation(UpperFrom + Upper * 0.5f, AlongUpper);
			LimbParts[L]->SetRelativeScale3D(FVector(9.f, 9.f, UpperLen) / 100.f);
			LimbParts[L + 1]->SetRelativeLocationAndRotation(UpperFrom + Upper.GetSafeNormal() * 7.f, AlongUpper);
			LimbParts[L + 1]->SetRelativeScale3D(FVector(12.5f, 12.5f, 14.f) / 100.f);
			LimbParts[L + 2]->SetRelativeLocation(Elbow);
			LimbParts[L + 2]->SetRelativeScale3D(FVector(9.5f) / 100.f);
			// the fist closes around the other hand; the thumb wraps over the opponent's knuckles
			LimbParts[L + 3]->SetRelativeLocationAndRotation(HandC, AlongArm);
			LimbParts[L + 3]->SetRelativeScale3D(FVector(10.f, 8.f, 11.f) / 100.f);
			const FVector ThumbAt = Clasp + ClaspUp * 4.5f - FVector(Sign * 2.f, 0.f, 0.f) + FVector(0.f, -Sign * 3.f, 0.f);
			LimbParts[L + 4]->SetRelativeLocationAndRotation(ThumbAt, FRotationMatrix::MakeFromZX(FVector(Sign, 0.f, 0.f), ClaspUp).Rotator());
			LimbParts[L + 4]->SetRelativeScale3D(FVector(3.2f, 3.2f, 8.f) / 100.f);
		}

		// the free hand grips the peg on the player's left: shoulder -> elbow (bent out and back) -> fist on the peg;
		// it squeezes harder (lower, tighter) with the strain
		if (bFree && FreeParts[F] && FreeParts[F + 1] && FreeParts[F + 2] && FreeParts[F + 3])
		{
			const FVector LeftDir(0.f, Sign, 0.f);      // A faces +X: left is -Y; B faces -X: left is +Y
			const FVector FacingDir(-Sign, 0.f, 0.f);
			const float Squeeze = bFight ? FMath::Min(Strain, 1.f) : 0.f;
			// the peg stands at (Sign * 12, Sign * 38) on the table top (see ApplyPlatformLayout)
			const FVector Fist = FVector(Sign * 13.5f, Sign * 38.f, Top.Z + 7.f - 1.5f * Squeeze) + Judder * 0.3f;
			const FVector LShoulder = ShoulderLocal(i, Body, true);
			FVector ToFist = Fist - LShoulder;
			const float Reach = FMath::Max(ToFist.Size(), 1.f);
			const FVector D = ToFist / Reach;
			// two equal bones a little longer than half the reach: the elbow always bends
			const float Bone = FMath::Max(Reach * 0.56f, 20.f);
			const float Along = Reach * 0.5f;
			const float Out = FMath::Sqrt(FMath::Max(Bone * Bone - Along * Along, 0.f));
			FVector Pole = (LeftDir * 0.8f - FacingDir * 0.4f - FVector::UpVector * 0.3f);
			Pole = (Pole - D * FVector::DotProduct(Pole, D)).GetSafeNormal(UE_SMALL_NUMBER, LeftDir);
			const FVector LElbow = LShoulder + D * Along + Pole * Out;
			const FVector UpperV = LElbow - LShoulder;
			const FVector ForeV = Fist - LElbow;
			const FRotator UpperRot = FRotationMatrix::MakeFromZX(UpperV.GetSafeNormal(), FVector::UpVector).Rotator();
			const FRotator ForeRot = FRotationMatrix::MakeFromZX(ForeV.GetSafeNormal(), FVector::UpVector).Rotator();
			FreeParts[F]->SetRelativeLocationAndRotation(LShoulder + UpperV * 0.5f, UpperRot);
			FreeParts[F]->SetRelativeScale3D(FVector(8.5f, 8.5f, UpperV.Size()) / 100.f);
			FreeParts[F + 1]->SetRelativeLocationAndRotation(LShoulder + UpperV.GetSafeNormal() * 7.f, UpperRot);
			FreeParts[F + 1]->SetRelativeScale3D(FVector(12.f, 12.f, 14.f) / 100.f);
			FreeParts[F + 2]->SetRelativeLocationAndRotation(LElbow + ForeV * 0.5f, ForeRot);
			FreeParts[F + 2]->SetRelativeScale3D(FVector(7.4f, 6.8f, ForeV.Size() + 4.f) / 100.f);
			FreeParts[F + 3]->SetRelativeLocationAndRotation(Fist, ForeRot);
			FreeParts[F + 3]->SetRelativeScale3D(FVector(9.5f, 8.f, 9.f - 1.f * Squeeze) / 100.f);
		}

		// a bracing or surging arm tenses (redder), a cramped arm flashes red and goes pale
		const bool bTense = bFight && ((BraceMask | SurgeMask) & (1 << i)) != 0;
		const bool bCramp = bFight && CrampLeft[i] > 0.f;
		FLinearColor Col = bCramp ? FLinearColor(0.80f, 0.74f, 0.70f) : bTense ? FLinearColor(0.92f, 0.42f, 0.32f) : Skin;
		if (CrampJudder[i] > 0.55f)
		{
			Col = FMath::Lerp(Col, FLinearColor(1.f, 0.12f, 0.08f), (CrampJudder[i] - 0.55f) / 0.45f);
		}
		if (ArmMids.IsValidIndex(i) && ArmMids[i])
		{
			ArmMids[i]->SetVectorParameterValue(TEXT("Color"), Col);
		}
		for (const int32 K : { 0, 2, 3, 4 })
		{
			if (LimbMids.IsValidIndex(L + K) && LimbMids[L + K])
			{
				LimbMids[L + K]->SetVectorParameterValue(TEXT("Color"), Col);
			}
		}
	}
	// the interlocked fingers (or the waiting open hand)
	if (UStaticMeshComponent* Fingers = ArmParts[2])
	{
		Fingers->SetRelativeLocationAndRotation(Clasp + (bBoth ? ClaspUp * 1.5f : FVector::ZeroVector), FRotationMatrix::MakeFromZX(ClaspUp, FVector(1.f, 0.f, 0.f)).Rotator());
		Fingers->SetRelativeScale3D((bBoth ? FVector(9.f, 8.f, 9.f) : FVector(9.f, 11.f, 12.f)) / 100.f);
	}

	// effort breaths now and then (more often with the strain), never piling up
	StrainTimer -= DeltaSeconds;
	if (bFight && StrainTimer <= 0.f)
	{
		StrainTimer = FMath::FRandRange(0.9f, 1.4f) / (0.8f + 0.6f * Strain);
		URYTactileFX::SoundThrottled(this, StrainThrottle, 0.6f, StrainSound, ERYProcSfx::Strain, GetActorTransform().TransformPosition(Clasp), 0.2f + 0.25f * Strain, FMath::FRandRange(0.85f, 1.05f) + 0.1f * Strain);
	}
}
