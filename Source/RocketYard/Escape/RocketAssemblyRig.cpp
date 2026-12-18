// Rocket Yard - G-24: ARocketSiteBase as a station with a 2D task screen (ERYTask::Rocket): who is at it, the tasks the
// team has done in this stage and the parts built in at its end. The rig next to the console is a prop: it shows the tasks
// done (bolts, seam, gauge) and gives the sparks and sounds of the work to everyone near.
#include "Escape/RocketSiteBase.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UI/TaskScreen/RYTaskRocket.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketRig
{
	// Rig space (cm): the boards face +X (toward the player), Y runs sideways, Z up from the ground.
	// Seen by a player in front of the rig, +Y is on the left: the bolt panel left, the seam in the middle, the fuel right.
	const FVector BoltPanelCenter(1.5f, 62.f, 112.f);
	constexpr float BoltSpread = 14.f;
	constexpr float BoltOutX = 9.f;     // head centre with the bolt out
	constexpr float BoltInX = 4.75f;    // head centre screwed in
	constexpr float ShaftBehind = 5.25f;
	constexpr int32 Bolts = 4;

	const FVector SeamCenter(3.4f, 0.f, 115.f);
	constexpr float SeamHalfLength = 26.f;
	constexpr float BeadSize = 5.f;
	constexpr int32 Beads = 12;

	const FVector TankCenter(18.f, -64.f, 30.f);
	const FVector NozzleCenter(18.f, -64.f, 66.f);
	const FVector NozzleTop(18.f, -64.f, 72.f);
	const FVector HoseCenter(10.f, -64.f, 92.f);
	const FVector DialCenter(3.5f, -64.f, 134.f);
	constexpr float DialRadius = 13.f;
	constexpr float NeedleMinDeg = -120.f;
	constexpr float NeedleMaxDeg = 120.f;

	// The others hear and see the work at most this often (s), and only this near (cm)
	constexpr double PulseInterval = 0.25;
	constexpr float PulseRadius = 4000.f;

	const FLinearColor FrameColor(0.07f, 0.08f, 0.095f);
	const FLinearColor SteelColor(0.36f, 0.37f, 0.39f);
	const FLinearColor BoltColor(0.58f, 0.57f, 0.55f);
	const FLinearColor ShaftColor(0.3f, 0.3f, 0.3f);
	const FLinearColor PlateColor(0.42f, 0.44f, 0.47f);
	const FLinearColor GrooveColor(0.02f, 0.02f, 0.02f);
	const FLinearColor BeadColor(0.17f, 0.16f, 0.155f);
	const FLinearColor TankColor(0.72f, 0.2f, 0.06f);
	const FLinearColor DarkColor(0.05f, 0.05f, 0.05f);
	const FLinearColor DialColor(0.9f, 0.9f, 0.86f);
	const FLinearColor MarkColor(0.1f, 0.1f, 0.1f);
	const FLinearColor NeedleColor(0.85f, 0.08f, 0.04f);
	const FLinearColor GreenColor(0.1f, 0.75f, 0.15f);

	FVector BoltLocal(int32 Index, float X)
	{
		// top-left, top-right, bottom-right, bottom-left as the player sees the panel
		static const float SY[] = { 1.f, -1.f, -1.f, 1.f };
		static const float SZ[] = { 1.f, 1.f, -1.f, -1.f };
		const int32 I = FMath::Clamp(Index, 0, Bolts - 1);
		return FVector(X, BoltPanelCenter.Y + SY[I] * BoltSpread, BoltPanelCenter.Z + SZ[I] * BoltSpread);
	}

	/** The gauge's scale: 0 no task of the stage done, 1 all of them (degrees from straight up) */
	float DialAngle(float Share)
	{
		return FMath::Lerp(NeedleMinDeg, NeedleMaxDeg, Share);
	}

	FVector DialPoint(float AngleDeg, float Radius, float X)
	{
		// Angle from straight up, clockwise as the player sees the dial (toward -Y)
		const float A = FMath::DegreesToRadians(AngleDeg);
		return FVector(X, DialCenter.Y - FMath::Sin(A) * Radius, DialCenter.Z + FMath::Cos(A) * Radius);
	}

	UStaticMeshComponent* MakeMesh(AActor* Owner, const TCHAR* Name, USceneComponent* Parent, UStaticMesh* Mesh,
		const FVector& Loc, const FRotator& Rot, const FVector& SizeCm, bool bCollide)
	{
		UStaticMeshComponent* C = Owner->CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Parent);
		C->SetStaticMesh(Mesh);
		C->SetRelativeLocationAndRotation(Loc, Rot);
		C->SetRelativeScale3D(SizeCm / 100.f);
		C->SetMobility(EComponentMobility::Movable);
		if (bCollide)
		{
			C->SetCollisionProfileName(TEXT("BlockAll"));
		}
		else
		{
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		C->SetCanEverAffectNavigation(bCollide);
		C->SetGenerateOverlapEvents(false);
		return C;
	}
}

// ---------------------------------------------------------------------------------------------------------- server

FVector ARocketSiteBase::TactileAnchor() const
{
	// Halfway between the console and the rig: [E] works at both, and neither end is farther away than the other
	return RigRoot ? (GetActorLocation() + RigRoot->GetComponentLocation()) * 0.5f : GetActorLocation();
}

bool ARocketSiteBase::PlayerHasPart(const APC_PrisonerController* Player, FName PartId) const
{
	if (HasPartReady(PartId))
	{
		return true;
	}
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	return Stash && (Stash->CountItem(true, PartId) > 0 || Stash->HasInfiniteItems());
}

TArray<FName> ARocketSiteBase::GetMissingParts(const APC_PrisonerController* Player) const
{
	TArray<FName> Missing = GetStageParts();
	Missing.RemoveAll([this, Player](FName PartId) { return PlayerHasPart(Player, PartId); });
	return Missing;
}

bool ARocketSiteBase::CanUseRig(const APC_PrisonerController* Player) const
{
	// One pair of hands at the rig at a time
	const APC_PrisonerController* Worker = RigWorker.Get();
	if (!Worker || Worker == Player)
	{
		return true;
	}
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Worker);
	return !(Tactile && Tactile->IsWorkingAt(this));
}

void ARocketSiteBase::ServerBeginWork(APC_PrisonerController* Player)
{
	if (StageTasksDone >= TasksPerStage)
	{
		// The work is done already, only a part was missing at its end
		FString Reward;
		ServerBuildInStage(Player, Reward);
		return;
	}
	// Taken before the session begins: it may end at once (another window is up on the player's machine)
	RigWorker = Player;
	WorkStage = CurrentStage;
	LastPulseTime = -100.0;
	if (!URYTactileComponent::FindFor(Player)->ServerBeginSession(this))
	{
		RigWorker = nullptr;
	}
}

void ARocketSiteBase::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	// RYRocket::EParam
	Out = { static_cast<float>(GetScreenStage()), static_cast<float>(FMath::Clamp(StageTasksDone, 0, TasksPerStage - 1)) };
}

void ARocketSiteBase::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!HasAuthority() || !PC || RigWorker.Get() != PC || WorkStage != CurrentStage)
	{
		return;
	}
	if (Event.Id == RYRocket::EvTaskDone)
	{
		// The team's count: one task after the other, whoever did them
		if (StageTasksDone < TasksPerStage && FMath::RoundToInt(Event.A) == StageTasksDone)
		{
			SetStageTasksDone(StageTasksDone + 1);
		}
	}
	else if (Event.Id == RYRocket::EvWork)
	{
		const double Now = GetWorld()->GetTimeSeconds();
		if (Now - LastPulseTime >= RocketRig::PulseInterval)
		{
			LastPulseTime = Now;
			WorkPulse.Kind = static_cast<uint8>(FMath::RoundToInt(Event.A));
			++WorkPulse.Count;
			OnRep_WorkPulse(); // the listen-server host gets no OnRep
		}
	}
}

void ARocketSiteBase::TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward)
{
	if (HasAuthority() && PC && RigWorker.Get() == PC && WorkStage == CurrentStage && Outcome == 1)
	{
		ServerBuildInStage(PC, OutReward);
	}
}

void ARocketSiteBase::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	// an old worker's late end must not free the rig under the next one
	if (!HasAuthority() || RigWorker.Get() != PC)
	{
		return;
	}
	RigWorker = nullptr;
	// The last task was done but the player left before the screen's ending: the work counts. After Finished the parts
	// are built in already, or one is missing and TaskServerFinished said so
	if (PC && Reason != ERYTactileEndReason::Finished && WorkStage == CurrentStage && StageTasksDone >= TasksPerStage)
	{
		FString Reward;
		ServerBuildInStage(PC, Reward);
	}
}

bool ARocketSiteBase::ServerBuildInStage(APC_PrisonerController* Player, FString& OutReward)
{
	auto Tell = [Player](const FString& Msg, ENotifySeverity Severity)
	{
		Player->Client_ShowStatusMessage(FText::FromString(Msg), Severity);
	};
	const TArray<FName> Missing = GetMissingParts(Player);
	if (Missing.Num() > 0)
	{
		Tell(FString::Printf(TEXT("'%s' takilamadi: parca ekipte yok. Yapilan is duruyor, parca gelince [E] ile tak."), *GetPartNames(Missing)), ENotifySeverity::Warning);
		OutReward = TEXT("Par\u00E7a eksik");
		return false;
	}
	const TArray<FName> Parts = GetStageParts(); // a copy: every part changes the stage
	for (const FName PartId : Parts)
	{
		if (!CompleteAssemblyStep(Player, PartId))
		{
			return false;
		}
	}
	OutReward = GetPartNames(Parts) + TEXT(" tak\u0131ld\u0131");
	Tell(GetNextPartId().IsNone()
		? FString(TEXT("ROKET HAZIR! Konsola basip binebilirsiniz."))
		: FString::Printf(TEXT("Parca takildi! Siradaki: %s"), *GetPartNames(GetStageParts())), ENotifySeverity::Success);
	ForceNetUpdate();
	return true;
}

void ARocketSiteBase::SetStageTasksDone(int32 Count)
{
	if (StageTasksDone != Count)
	{
		const int32 Old = StageTasksDone;
		StageTasksDone = Count;
		OnRep_StageTasksDone(Old); // the listen-server host gets no OnRep
		ForceNetUpdate();
	}
}

void ARocketSiteBase::ServerCheckWorker()
{
	const APC_PrisonerController* PC = RigWorker.Get();
	URYTactileComponent* Tactile = PC ? URYTactileComponent::FindFor(PC) : nullptr;
	if (!Tactile || !Tactile->IsWorkingAt(this))
	{
		RigWorker = nullptr; // the session ended somewhere else
	}
	else if (WorkStage != CurrentStage)
	{
		Tactile->ServerEndSession(ERYTactileEndReason::Interrupted); // the part was built in another way meanwhile
	}
}

void ARocketSiteBase::ServerEndRigSession(ERYTactileEndReason Reason)
{
	const APC_PrisonerController* PC = RigWorker.Get();
	RigWorker = nullptr; // first: TactileServerEnded has nothing left to do for this worker
	if (URYTactileComponent* Tactile = PC ? URYTactileComponent::FindFor(PC) : nullptr; Tactile && Tactile->IsWorkingAt(this))
	{
		Tactile->ServerEndSession(Reason);
	}
}

// ---------------------------------------------------------------------------------------------------------- the rig

void ARocketSiteBase::BuildRig()
{
	using namespace RocketRig;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	UStaticMesh* Cube = CubeFinder.Object;
	UStaticMesh* Cyl = CylFinder.Object;
	UStaticMesh* Sphere = SphereFinder.Object;
	const FRotator AlongX(90.f, 0.f, 0.f); // a cylinder's axis turned to point at the player

	RigRoot = CreateDefaultSubobject<USceneComponent>(TEXT("RigRoot"));
	RigRoot->SetupAttachment(RootComponent);
	RigRoot->SetRelativeLocationAndRotation(RigOffset, FRotator(0.f, RigYaw, 0.f));

	RigFrame = MakeMesh(this, TEXT("RigFrame"), RigRoot, Cube, FVector(-3.f, 0.f, 108.f), FRotator::ZeroRotator, FVector(4.f, 196.f, 104.f), true);
	for (int32 i = 0; i < 2; ++i)
	{
		RigLegs.Add(MakeMesh(this, i == 0 ? TEXT("RigLeg_0") : TEXT("RigLeg_1"), RigRoot, Cube, FVector(-3.f, i == 0 ? 92.f : -92.f, 28.f),
			FRotator::ZeroRotator, FVector(6.f, 8.f, 56.f), true));
	}

	// [E] on the rig itself (the console's own box is the other way in)
	RigInteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("RigInteractBox"));
	RigInteractBox->SetupAttachment(RigRoot);
	RigInteractBox->SetRelativeLocation(FVector(16.f, 0.f, 100.f));
	RigInteractBox->SetBoxExtent(FVector(22.f, 100.f, 62.f));
	RigInteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	RigInteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	RigInteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	RigInteractBox->SetCanEverAffectNavigation(false);

	// The first task's sign: a plate with four bolts, out or screwed in (UpdateRig)
	BoltPanel = MakeMesh(this, TEXT("BoltPanel"), RigRoot, Cube, BoltPanelCenter, FRotator::ZeroRotator, FVector(3.f, 46.f, 46.f), false);
	for (int32 i = 0; i < Bolts; ++i)
	{
		BoltHeads.Add(MakeMesh(this, *FString::Printf(TEXT("BoltHead_%d"), i), RigRoot, Cube, BoltLocal(i, BoltOutX), FRotator::ZeroRotator,
			FVector(3.5f, 6.f, 6.f), false));
		BoltShafts.Add(MakeMesh(this, *FString::Printf(TEXT("BoltShaft_%d"), i), RigRoot, Cyl, BoltLocal(i, BoltOutX - ShaftBehind), AlongX,
			FVector(2.6f, 2.6f, 7.f), false));
	}

	// The second task's sign: two hull plates with an open groove between them, or the weld beads in it
	WeldPlates.Add(MakeMesh(this, TEXT("WeldPlate_0"), RigRoot, Cube, FVector(1.5f, 0.f, SeamCenter.Z + 12.5f), FRotator::ZeroRotator, FVector(3.f, 60.f, 25.f), false));
	WeldPlates.Add(MakeMesh(this, TEXT("WeldPlate_1"), RigRoot, Cube, FVector(1.5f, 0.f, SeamCenter.Z - 12.5f), FRotator::ZeroRotator, FVector(3.f, 60.f, 25.f), false));
	WeldSeam = MakeMesh(this, TEXT("WeldSeam"), RigRoot, Cube, SeamCenter, FRotator::ZeroRotator, FVector(1.f, SeamHalfLength * 2.f + 2.f, 1.6f), false);
	for (int32 i = 0; i < Beads; ++i)
	{
		const FVector At = SeamCenter + FVector(0.f, SeamHalfLength * (1.f - 2.f * i / (Beads - 1)), 0.f);
		UStaticMeshComponent* Bead = MakeMesh(this, *FString::Printf(TEXT("WeldBead_%d"), i), RigRoot, Sphere, At, FRotator::ZeroRotator, FVector(BeadSize), false);
		Bead->SetVisibility(false);
		Bead->SetCastShadow(false);
		WeldBeadMeshes.Add(Bead);
	}

	// A fuel tank with its hose, and the gauge on the board: how much of the stage is done
	FuelTank = MakeMesh(this, TEXT("FuelTank"), RigRoot, Cyl, TankCenter, FRotator::ZeroRotator, FVector(32.f, 32.f, 60.f), true);
	FuelNozzle = MakeMesh(this, TEXT("FuelNozzle"), RigRoot, Cyl, NozzleCenter, FRotator::ZeroRotator, FVector(9.f, 9.f, 12.f), false);
	FuelHose = MakeMesh(this, TEXT("FuelHose"), RigRoot, Cyl, HoseCenter, FRotator(18.f, 0.f, 0.f), FVector(3.5f, 3.5f, 44.f), false);
	GaugeDial = MakeMesh(this, TEXT("GaugeDial"), RigRoot, Cyl, DialCenter, AlongX, FVector(DialRadius * 2.f, DialRadius * 2.f, 2.f), false);
	for (int32 i = 0; i <= TasksPerStage; ++i)
	{
		GaugeMarks.Add(MakeMesh(this, *FString::Printf(TEXT("GaugeMark_%d"), i), RigRoot, Cube,
			DialPoint(DialAngle(static_cast<float>(i) / TasksPerStage), DialRadius - 2.f, DialCenter.X + 1.3f), FRotator::ZeroRotator, FVector(0.8f, 2.4f, 2.4f), false));
	}
	GaugeNeedlePivot = CreateDefaultSubobject<USceneComponent>(TEXT("GaugeNeedlePivot"));
	GaugeNeedlePivot->SetupAttachment(RigRoot);
	GaugeNeedlePivot->SetRelativeLocation(FVector(DialCenter.X + 1.8f, DialCenter.Y, DialCenter.Z));
	GaugeNeedle = MakeMesh(this, TEXT("GaugeNeedle"), GaugeNeedlePivot, Cube, FVector(0.f, 0.f, 5.f), FRotator::ZeroRotator, FVector(0.8f, 1.2f, 11.f), false);
}

void ARocketSiteBase::ApplyRigArt()
{
	// The art team's meshes replace the shapes as they are authored (1 unit = 1 cm, pivot where the shape's centre is)
	auto Use = [](UStaticMeshComponent* C, UStaticMesh* Mesh)
	{
		if (C && Mesh)
		{
			C->SetStaticMesh(Mesh);
			C->SetRelativeScale3D(FVector::OneVector);
		}
	};
	Use(RigFrame, RigFrameMesh);
	Use(BoltPanel, BoltPanelMesh);
	for (UStaticMeshComponent* C : BoltHeads)
	{
		Use(C, BoltHeadMesh);
	}
	for (UStaticMeshComponent* C : WeldPlates)
	{
		Use(C, WeldPlateMesh);
	}
	for (UStaticMeshComponent* C : WeldBeadMeshes)
	{
		Use(C, WeldBeadMesh);
	}
	Use(FuelTank, FuelTankMesh);
	Use(GaugeDial, GaugeDialMesh);
	Use(GaugeNeedle, GaugeNeedleMesh);
	// The engine shapes need turning / centring; an art mesh is authored in place (dial facing +X, needle pivot at the hub)
	if (GaugeDial && GaugeDialMesh)
	{
		GaugeDial->SetRelativeRotation(FRotator::ZeroRotator);
	}
	if (GaugeNeedle && GaugeNeedleMesh)
	{
		GaugeNeedle->SetRelativeLocation(FVector::ZeroVector);
	}
	// An art frame brings its own legs
	for (UStaticMeshComponent* Leg : RigLegs)
	{
		if (Leg)
		{
			Leg->SetVisibility(!RigFrameMesh);
			Leg->SetCollisionEnabled(RigFrameMesh ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
		}
	}

	// The rig stands where the level designer put it (RigOffset / RigYaw may be edited on the instance)
	if (RigRoot)
	{
		RigRoot->SetRelativeLocationAndRotation(RigOffset, FRotator(0.f, RigYaw, 0.f));
	}
}

void ARocketSiteBase::PaintRig()
{
	using namespace RocketRig;
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	// Only the code shapes are painted; an art mesh keeps its own materials
	auto PaintShape = [](UStaticMeshComponent* C, UStaticMesh* ArtSlot, const FLinearColor& Color, float Glow = 0.f)
	{
		if (C && !ArtSlot)
		{
			URYTactileFX::Paint(C, Color, Glow);
		}
	};
	auto PaintAll = [&PaintShape](const TArray<TObjectPtr<UStaticMeshComponent>>& Shapes, UStaticMesh* ArtSlot, const FLinearColor& Color)
	{
		for (UStaticMeshComponent* C : Shapes)
		{
			PaintShape(C, ArtSlot, Color);
		}
	};
	PaintShape(RigFrame, RigFrameMesh, FrameColor);
	PaintAll(RigLegs, nullptr, FrameColor);
	PaintShape(BoltPanel, BoltPanelMesh, SteelColor);
	PaintAll(BoltHeads, BoltHeadMesh, BoltColor);
	PaintAll(BoltShafts, nullptr, ShaftColor);
	PaintAll(WeldPlates, WeldPlateMesh, PlateColor);
	PaintShape(WeldSeam, nullptr, GrooveColor);
	PaintAll(WeldBeadMeshes, WeldBeadMesh, BeadColor);
	PaintShape(FuelTank, FuelTankMesh, TankColor);
	PaintShape(FuelNozzle, nullptr, DarkColor);
	PaintShape(FuelHose, nullptr, DarkColor);
	PaintShape(GaugeDial, GaugeDialMesh, DialColor);
	PaintAll(GaugeMarks, nullptr, MarkColor);
	if (GaugeMarks.Num() > 0)
	{
		PaintShape(GaugeMarks.Last(), nullptr, GreenColor, 2.5f); // the stage is complete here
	}
	PaintShape(GaugeNeedle, GaugeNeedleMesh, NeedleColor, 3.f);
}

void ARocketSiteBase::UpdateRig()
{
	using namespace RocketRig;
	// Everything on the rig is done once the rocket is
	const int32 Done = CurrentStage == ERocketStage::Stage5_ReadyToLaunch ? TasksPerStage : FMath::Clamp(StageTasksDone, 0, TasksPerStage);
	const float BoltX = Done >= 1 ? BoltInX : BoltOutX;
	for (int32 i = 0; i < BoltHeads.Num(); ++i)
	{
		if (BoltHeads[i])
		{
			BoltHeads[i]->SetRelativeLocation(BoltLocal(i, BoltX));
		}
	}
	for (int32 i = 0; i < BoltShafts.Num(); ++i)
	{
		if (BoltShafts[i])
		{
			BoltShafts[i]->SetRelativeLocation(BoltLocal(i, BoltX - ShaftBehind));
		}
	}
	for (UStaticMeshComponent* Bead : WeldBeadMeshes)
	{
		if (Bead)
		{
			Bead->SetVisibility(Done >= 2);
		}
	}
	if (GaugeNeedlePivot)
	{
		const float Angle = DialAngle(static_cast<float>(Done) / TasksPerStage);
		GaugeNeedlePivot->SetRelativeRotation(FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Angle)));
	}
}

bool ARocketSiteBase::ShowsWorkHere() const
{
	// A player who just joined gets the counts with the site itself: that is no work being done now
	const UWorld* World = GetWorld();
	if (!World || !World->GetGameInstance() || !RigRoot || !URYTactileFX::ShowsCosmetics(this) || (!HasAuthority() && GetGameTimeSinceCreation() < 1.f))
	{
		return false;
	}
	const APlayerController* Local = World->GetGameInstance()->GetFirstLocalPlayerController(World);
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Local);
	if (!Local || (Tactile && Tactile->IsWorkingAt(this)))
	{
		return false; // the worker sees and hears it on the screen
	}
	FVector ViewLoc;
	FRotator ViewRot;
	Local->GetPlayerViewPoint(ViewLoc, ViewRot);
	return FVector::DistSquared(ViewLoc, RigRoot->GetComponentLocation()) < FMath::Square(RocketRig::PulseRadius);
}

void ARocketSiteBase::OnRep_StageTasksDone(int32 OldValue)
{
	UpdateRig();
	// A task done or the part built in: a solid knock at the rig
	if (ShowsWorkHere())
	{
		URYTactileFX::Sound(this, StepDoneSound, ERYProcSfx::Thud, RigRoot->GetComponentLocation() + FVector(0.f, 0.f, 110.f), 0.7f, 1.1f);
	}
}

void ARocketSiteBase::OnRep_WorkPulse()
{
	if (!ShowsWorkHere())
	{
		return;
	}
	const FTransform& Rig = RigRoot->GetComponentTransform();
	const FVector Out = RigRoot->GetForwardVector();
	const FVector Panel = Rig.TransformPosition(RocketRig::BoltPanelCenter + FVector(6.f, 0.f, 0.f));
	const FVector Seam = Rig.TransformPosition(RocketRig::SeamCenter + FVector(1.5f, FMath::FRandRange(-RocketRig::SeamHalfLength, RocketRig::SeamHalfLength), 0.f));
	const FVector Nozzle = Rig.TransformPosition(RocketRig::NozzleTop);
	const float Pitch = FMath::FRandRange(0.92f, 1.08f);
	switch (static_cast<RYRocket::EWork>(WorkPulse.Kind))
	{
	case RYRocket::WorkClank:
		URYTactileFX::Sound(this, RatchetSound, ERYProcSfx::Ratchet, Panel, 0.8f, Pitch);
		break;
	case RYRocket::WorkSpark:
		URYTactileFX::Burst(this, Panel, Out, FRYBurstParams::Sparks(8), BoltStripFX);
		URYTactileFX::Sound(this, MissClankSound, ERYProcSfx::Click, Panel, 0.6f, 0.7f * Pitch);
		break;
	case RYRocket::WorkWeld:
		URYTactileFX::Burst(this, Seam, (Out + FVector(0.f, 0.f, 0.4f)).GetSafeNormal(), FRYBurstParams::WeldSparks(5), WeldSparksFX);
		// a little off the plate, so the arc lights the rig and the welder, not one white spot
		URYTactileFX::Flash(this, Seam + Out * 28.f, FLinearColor(0.62f, 0.78f, 1.f), 420.f, 320.f, 0.2f, 0.6f);
		URYTactileFX::Sound(this, WeldArcSound, ERYProcSfx::Arc, Seam, 0.55f, Pitch);
		break;
	case RYRocket::WorkHiss:
		URYTactileFX::Burst(this, Nozzle, FVector::UpVector, FRYBurstParams::Steam(6), FuelSteamFX);
		URYTactileFX::Sound(this, FuelOverflowSound, ERYProcSfx::Hiss, Nozzle, 0.6f, 0.9f * Pitch);
		break;
	case RYRocket::WorkPump:
		URYTactileFX::Sound(this, FuelPumpSound, ERYProcSfx::Pump, Nozzle, 0.6f, Pitch);
		break;
	case RYRocket::WorkBad:
		URYTactileFX::Burst(this, Seam, FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.2f, 0.2f, 0.2f), 4), WeldSmokeFX);
		URYTactileFX::Sound(this, BoltStripSound, ERYProcSfx::Crack, Panel, 0.8f, 1.3f * Pitch);
		break;
	}
}
