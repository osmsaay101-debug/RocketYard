// Rocket Yard - G-120: ARocketSiteBase as a station worked by hand (before: a 2D task screen, G-24): who is at it, the part each
// task that is done puts on the rocket (G-53: one task, one part), and the rig next to the console: a board with four bolts, a
// weld seam and a pressure gauge. The rules are in Escape/RocketAssemblyRules.h; the rig shows the worker his own copy of them
// close up, everyone else the tasks done and the sparks and sounds of the work.
#include "Escape/RocketSiteBase.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Escape/RocketAssemblyRules.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketRig
{
	// Rig space (cm): the boards face +X (toward the player), Y runs sideways, Z up from the ground. Seen by a player in front
	// of the rig +Y is on the left: the bolts left, the seam in the middle, the gauge right.
	// The models are made in the same places (Tools/Blender/build_tactile_props_g120.py).
	const FVector Boards[RYRocket::TasksInStage] = { FVector(3.f, 62.f, 112.f), FVector(3.4f, 0.f, 115.f), FVector(5.f, -64.f, 114.f) };
	constexpr float BoltOut = 5.4f;     // under the head, from the board: out and screwed in
	constexpr float BoltIn = 0.6f;
	constexpr float HeadMiddle = 1.7f;
	constexpr int32 Beads = FRocketRigHand::NumBeads;
	constexpr int32 Marks = 7;          // the green band of the gauge
	const FVector DialCenter(5.6f, -64.f, 128.f);
	constexpr float NeedleSweep = 240.f; // degrees, half of it to either side of straight up
	const FVector PumpTop(16.f, -64.f, 98.f);
	constexpr float PumpStroke = 8.f;
	const FVector Valve(16.f, -50.f, 112.f);

	// where the view stands for each board and what it looks at
	const FVector ViewFrom[RYRocket::TasksInStage] = { FVector(68.f, 54.f, 121.f), FVector(62.f, -7.f, 124.f), FVector(98.f, -55.f, 122.f) };
	constexpr float ViewFov = 60.f;
	constexpr float ViewFollows = 0.12f; // the view leans after the hand by this much

	constexpr double HandScale = 1.8;   // cm per look unit
	constexpr double GripMin = 2.5, GripMax = 6; // how far the hand can be from the bolt it turns

	// The others hear and see the work at most this often (s), and only this near (cm)
	constexpr double PulseInterval = 0.25;
	constexpr float PulseRadius = 4000.f;

	/** A place on a board: Right and Up as the player sees it, Front out of the board (rig space) */
	FVector OnBoard(int32 Task, double Right, double Up, double Front)
	{
		return Boards[Task] + FVector(Front, -Right, Up);
	}

	/** Pressure 0..1 as the needle stands: degrees clockwise from straight up, for the player */
	float DialAngle(double Pressure)
	{
		return static_cast<float>((Pressure - 0.5) * NeedleSweep);
	}

	/** Dull red, orange, nearly white */
	FLinearColor HotColor(float Heat)
	{
		const FLinearColor Red(0.75f, 0.05f, 0.01f), Orange(1.f, 0.32f, 0.05f), White(1.f, 0.85f, 0.6f);
		return Heat < 0.5f ? FMath::Lerp(Red, Orange, Heat * 2.f) : FMath::Lerp(Orange, White, FMath::Min(1.f, Heat * 2.f - 1.f));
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
	// G-13: the admin "all items, unlimited" cheat has every part
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	return Stash && Stash->HasInfiniteItems() && !PartId.IsNone();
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
	// Taken before the session begins: it may end at once (a window is up on the player's machine)
	RigWorker = Player;
	WorkBuilt = PartsBuilt;
	LastPulseTime = -100.0;
	if (!URYTactileComponent::FindFor(Player)->ServerBeginSession(this))
	{
		RigWorker = nullptr;
	}
}

void ARocketSiteBase::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	// RYRocket::EParam. A task whose part is not here is not played: the work ends before it
	const int32 Done = FMath::Clamp(GetStageTasksDone(), 0, TasksPerStage - 1);
	Out = { static_cast<float>(GetWorkStage()), static_cast<float>(Done), static_cast<float>(Done + FMath::Max(1, CountPartsAtHand(PC))) };
}

void ARocketSiteBase::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!HasAuthority() || !PC || RigWorker.Get() != PC || PartsBuilt != WorkBuilt)
	{
		return;
	}
	if (Event.Id == RYRocket::EvTaskDone)
	{
		// The part goes on now, whoever watches the rocket sees it; leaving early takes nothing back
		if (FMath::RoundToInt(Event.A) == PartsBuilt % TasksPerStage && BuildNextPart(PC))
		{
			WorkBuilt = PartsBuilt;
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
	if (!HasAuthority() || !PC || RigWorker.Get() != PC || Outcome != 1)
	{
		return;
	}
	if (!IsFinished())
	{
		const FName Next = GetNextPartId();
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Roket %d/%d. Siradaki parca: %s%s"), PartsBuilt, PartCount, *GetPartLabel(Next),
			HasPartReady(Next) ? TEXT("") : TEXT(" (kacakcidan al)"))), ENotifySeverity::Success);
	}
}

void ARocketSiteBase::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	// an old worker's late end must not free the rig under the next one
	if (HasAuthority() && RigWorker.Get() == PC)
	{
		RigWorker = nullptr;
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
	else if (PartsBuilt != WorkBuilt)
	{
		Tactile->ServerEndSession(ERYTactileEndReason::Interrupted); // a part went on in another way meanwhile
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
	RigRoot = CreateDefaultSubobject<USceneComponent>(TEXT("RigRoot"));
	RigRoot->SetupAttachment(RootComponent);
	RigRoot->SetRelativeLocationAndRotation(RigOffset, FRotator(0.f, RigYaw, 0.f));

	auto Part = [this](const FString& Name, const TCHAR* Asset, bool bSolid = false)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*Name);
		C->SetupAttachment(RigRoot);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Tactile/%s.%s"), Asset, Asset)).Object);
		C->SetCollisionProfileName(bSolid ? TEXT("BlockAll") : TEXT("NoCollision"));
		C->SetCanEverAffectNavigation(bSolid);
		C->SetGenerateOverlapEvents(false);
		return C;
	};
	RigFrame = Part(TEXT("RigBench"), TEXT("SM_Rig_Frame"), true); // new names: the map still knows the old grey boxes

	// [E] on the rig itself (the console's own box is the other way in)
	RigInteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("RigInteractBox"));
	RigInteractBox->SetupAttachment(RigRoot);
	RigInteractBox->SetRelativeLocation(FVector(16.f, 0.f, 100.f));
	RigInteractBox->SetBoxExtent(FVector(22.f, 100.f, 62.f));
	RigInteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	RigInteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	RigInteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	RigInteractBox->SetCanEverAffectNavigation(false);

	for (int32 i = 0; i < RYRocket::NumBolts; ++i)
	{
		BoltSeats.Add(Part(FString::Printf(TEXT("BoltSeat_%d"), i), TEXT("SM_Rig_BoltSeat")));
		RigBolts.Add(Part(FString::Printf(TEXT("RigBolt_%d"), i), TEXT("SM_Rig_Bolt")));
	}
	WeldPlates = Part(TEXT("WeldPlates"), TEXT("SM_Rig_WeldPlates"));
	WeldPlates->SetRelativeLocation(Boards[RYRocket::TaskSeam]);
	for (int32 i = 0; i < Beads; ++i)
	{
		UStaticMeshComponent* Bead = Part(FString::Printf(TEXT("SeamBead_%d"), i), TEXT("SM_Rig_Bead"));
		Bead->SetVisibility(false);
		Bead->SetCastShadow(false);
		WeldBeads.Add(Bead);
	}
	for (int32 i = 0; i < Marks; ++i)
	{
		UStaticMeshComponent* Mark = Part(FString::Printf(TEXT("BandMark_%d"), i), TEXT("SM_Rig_GaugeMark"));
		Mark->SetRelativeLocation(DialCenter);
		Mark->SetCastShadow(false);
		GaugeMarks.Add(Mark);
	}
	GaugeNeedle = Part(TEXT("DialNeedle"), TEXT("SM_Rig_Needle"));
	GaugeNeedle->SetRelativeLocation(DialCenter + FVector(0.8f, 0.f, 0.f));
	PumpHandle = Part(TEXT("PumpHandle"), TEXT("SM_Rig_PumpHandle"));
	PumpHandle->SetRelativeLocation(PumpTop);

	// the tools, only while the player of this machine works with them
	WorkSpanner = Part(TEXT("WorkSpanner"), TEXT("SM_Rig_Spanner"));
	WorkTorch = Part(TEXT("WorkTorch"), TEXT("SM_Rig_Torch"));
	WorkSpanner->SetVisibility(false);
	WorkTorch->SetVisibility(false);
}

void ARocketSiteBase::PlaceRig()
{
	// The rig stands where the level designer put it (RigOffset / RigYaw may be edited on the instance)
	if (RigRoot)
	{
		RigRoot->SetRelativeLocationAndRotation(RigOffset, FRotator(0.f, RigYaw, 0.f));
	}
}

void ARocketSiteBase::UpdateRig()
{
	if (bWorksHere)
	{
		return;
	}
	RYRocket::FLogic Idle;
	Idle.Start(1, { static_cast<float>(GetWorkStage()), static_cast<float>(GetStageTasksDone()) });
	RigHand = FRocketRigHand();
	DrawRig(Idle);
}

void ARocketSiteBase::DrawRig(const RYRocket::FLogic& Work)
{
	using namespace RocketRig;
	for (int32 i = 0; i < RigBolts.Num(); ++i)
	{
		double X, Y;
		RYRocket::BoltAt(Work.Stage, i, X, Y);
		const RYRocket::FBolt& Bolt = Work.Bolts[i];
		const float Turned = -FMath::RadiansToDegrees(static_cast<float>(Bolt.Rot)); // clockwise for the player
		BoltSeats[i]->SetRelativeLocation(OnBoard(RYRocket::TaskBolts, X, Y, 0.0));
		RigBolts[i]->SetRelativeLocationAndRotation(OnBoard(RYRocket::TaskBolts, X, Y, FMath::Lerp(BoltOut, BoltIn, static_cast<float>(Bolt.Share()))),
			FRotator(0.f, 0.f, Turned));
	}
	WeldPlates->SetRelativeRotation(FRotator(0.f, 0.f, Work.Stage % 2 ? 180.f : 0.f)); // the same curve upside down (RYRocket::SeamY)
	for (int32 i = 0; i < WeldBeads.Num(); ++i)
	{
		const RYRocket::FSeamPoint& P = Work.Seam[i * (RYRocket::NumSeam - 1) / (Beads - 1)];
		UStaticMeshComponent* Bead = WeldBeads[i];
		const bool bThere = P.Fill > 0.12;
		Bead->SetVisibility(bThere);
		if (!bThere)
		{
			continue;
		}
		// each bead lies along the groove, no two the same
		const double Slope = (RYRocket::SeamY(Work.Stage, P.X + 0.3) - RYRocket::SeamY(Work.Stage, P.X - 0.3)) / 0.6;
		const float Size = static_cast<float>(0.4 + 0.6 * P.Fill) * (i % 3 == 1 ? 1.08f : 1.f);
		Bead->SetRelativeLocationAndRotation(OnBoard(RYRocket::TaskSeam, P.X, P.Y, 0.0),
			FRotator(0.f, 0.f, FMath::RadiansToDegrees(static_cast<float>(FMath::Atan(Slope)))));
		Bead->SetRelativeScale3D(FVector(Size));
		ShowBeadHeat(i, RigHand.Heat[i]);
	}
	for (int32 i = 0; i < GaugeMarks.Num(); ++i)
	{
		const double At = FMath::Lerp(Work.Lo, Work.Hi, (i + 0.5) / GaugeMarks.Num());
		GaugeMarks[i]->SetRelativeRotation(FRotator(0.f, 0.f, -DialAngle(At)));
	}
	GaugeNeedle->SetRelativeRotation(FRotator(0.f, 0.f, -DialAngle(RigHand.Needle.Value)));
	PumpHandle->SetRelativeLocation(PumpTop - FVector(0.f, 0.f, RigHand.Pump * PumpStroke));
}

void ARocketSiteBase::ShowBeadHeat(int32 Index, float Heat)
{
	// a cold bead has the model's own material
	UStaticMeshComponent* Bead = WeldBeads[Index];
	const bool bGlows = Bead->GetNumOverrideMaterials() > 0;
	if (Heat < 0.03f || !URYTactileFX::ShowsCosmetics(this))
	{
		if (bGlows)
		{
			Bead->EmptyOverrideMaterials();
		}
		return;
	}
	UMaterialInstanceDynamic* Glow = bGlows ? Cast<UMaterialInstanceDynamic>(Bead->GetMaterial(0)) : URYTactileFX::Paint(Bead, FLinearColor::White, 1.f);
	if (Glow)
	{
		Glow->SetVectorParameterValue(TEXT("Color"), RocketRig::HotColor(Heat));
		Glow->SetScalarParameterValue(TEXT("Glow"), 0.6f + 7.f * Heat * Heat);
	}
}

// ---------------------------------------------------------------------------------------------------------- the worker's own machine

TSharedPtr<FRYTaskLogic> ARocketSiteBase::MakeHandGame() const
{
	return MakeShared<RYRocket::FLogic>();
}

void ARocketSiteBase::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	bWorksHere = true;
}

void ARocketSiteBase::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	WorkSpanner->SetVisibility(false);
	WorkTorch->SetVisibility(false);
	bWorksHere = false;
	UpdateRig();
}

bool ARocketSiteBase::TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move)
{
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	const RYRocket::FLogic* Work = Tactile ? static_cast<const RYRocket::FLogic*>(Tactile->GetLocalTask()) : nullptr;
	if (!Work)
	{
		return true;
	}
	FVector2D& At = RigHand.At;
	At += Move * RocketRig::HandScale;
	if (Work->Held >= 0)
	{
		// it pulls the spanner round: never far from the bolt, never on it
		FVector2D Bolt;
		RYRocket::BoltAt(Work->Stage, Work->Held, Bolt.X, Bolt.Y);
		const FVector2D Arm = At - Bolt;
		const double Length = Arm.Size();
		At = Length < 0.1 ? Bolt + FVector2D(RocketRig::GripMin, 0.0) : Bolt + Arm * (FMath::Clamp(Length, RocketRig::GripMin, RocketRig::GripMax) / Length);
	}
	At.X = FMath::Clamp(At.X, -34.0, 34.0);
	At.Y = FMath::Clamp(At.Y, -22.0, 22.0);
	return true;
}

void ARocketSiteBase::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (Tactile && (Action == ERYTactileAction::Press || Action == ERYTactileAction::Release))
	{
		Tactile->LocalTaskInput(Action == ERYTactileAction::Press ? RYRocket::InDown : RYRocket::InUp,
			FMath::RoundToInt32(RigHand.At.X * 100.0), FMath::RoundToInt32(RigHand.At.Y * 100.0));
	}
}

void ARocketSiteBase::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	using namespace RocketRig;
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (!Tactile || !RigRoot)
	{
		return;
	}
	Tactile->LocalTaskAim(RYRocket::InAim, FMath::RoundToInt32(RigHand.At.X * 100.0), FMath::RoundToInt32(RigHand.At.Y * 100.0));
	const RYRocket::FLogic* Work = static_cast<const RYRocket::FLogic*>(Tactile->GetLocalTask());
	if (!Work)
	{
		return;
	}
	const FTransform& Rig = RigRoot->GetComponentTransform();
	const int32 Task = Work->Cur;
	RigHand.NoteSeconds = FMath::Max(0.f, RigHand.NoteSeconds - DeltaSeconds);

	// what the picture adds to the rules: beads that cool slowly, a needle with a little weight, the pump
	for (int32 i = 0; i < Beads; ++i)
	{
		const RYRocket::FSeamPoint& P = Work->Seam[i * (RYRocket::NumSeam - 1) / (Beads - 1)];
		const float Melting = Work->bArc && P.Heat > 0.1 ? FMath::Min(1.f, static_cast<float>(P.Heat) * 1.8f) : 0.f;
		RigHand.Heat[i] = FMath::Max(Melting, RigHand.Heat[i] - DeltaSeconds * 0.3f);
	}
	RigHand.Needle.Update(static_cast<float>(Work->Press), DeltaSeconds, 3.5f, 0.5f);
	const double Stroke = FMath::Fmod(Work->Pump, 1.0);
	RigHand.Pump = FMath::FInterpTo(RigHand.Pump, Work->bPumping ? static_cast<float>(Stroke < 0.5 ? Stroke * 2.0 : 2.0 - Stroke * 2.0) : 0.f, DeltaSeconds, 20.f);
	DrawRig(*Work);

	// the tool in the hand
	const bool bBolts = Task == RYRocket::TaskBolts && Work->DoneT <= 0, bSeam = Task == RYRocket::TaskSeam && Work->DoneT <= 0;
	WorkSpanner->SetVisibility(bBolts);
	WorkTorch->SetVisibility(bSeam);
	if (bBolts)
	{
		FVector At = OnBoard(Task, Work->HX, Work->HY, BoltOut + 7.f);
		if (Work->Held >= 0)
		{
			double X, Y;
			RYRocket::BoltAt(Work->Stage, Work->Held, X, Y);
			At = OnBoard(Task, X, Y, FMath::Lerp(BoltOut, BoltIn, static_cast<float>(Work->Bolts[Work->Held].Share())) + HeadMiddle);
			RigHand.Spanner = FMath::RadiansToDegrees(static_cast<float>(Work->SpannerAngle)) - 90.f; // its handle is along +Z
		}
		else
		{
			RigHand.Spanner = FMath::FInterpTo(RigHand.Spanner, -130.f, DeltaSeconds, 6.f);
		}
		RigHand.ToolAt = RigHand.bToolOut ? FMath::VInterpTo(RigHand.ToolAt, At, DeltaSeconds, 26.f) : At;
		WorkSpanner->SetRelativeLocationAndRotation(RigHand.ToolAt, FRotator(0.f, 0.f, RigHand.Spanner));
	}
	else if (bSeam)
	{
		const FVector Shake = Work->bArc ? URYTactileFX::Tremor(static_cast<float>(GetWorld()->GetTimeSeconds()), 0.12f) : FVector::ZeroVector;
		WorkTorch->SetRelativeLocation(OnBoard(Task, Work->TX, Work->TY, Work->bArc ? 1.6 : 4.0) + Shake);
	}
	RigHand.bToolOut = bBolts || bSeam;

	if (Work->bArc)
	{
		RigHand.SparkTimer -= DeltaSeconds;
		RigHand.ArcTimer -= DeltaSeconds;
		const FVector Tip = Rig.TransformPosition(OnBoard(Task, Work->TX, Work->TY, 1.2));
		const FVector Front = RigRoot->GetForwardVector();
		if (RigHand.SparkTimer <= 0.f)
		{
			RigHand.SparkTimer = 0.14f;
			URYTactileFX::Burst(this, Tip, (Front + FVector(0.f, 0.f, 0.5f)).GetSafeNormal(), FRYBurstParams::WeldSparks(Work->OffSeam < RYRocket::SeamReach ? 5 : 2), WeldSparksFX);
			URYTactileFX::Flash(this, Tip + Front * 12.f, FLinearColor(0.62f, 0.78f, 1.f), 260.f, 220.f, 0.2f, 0.6f);
		}
		if (RigHand.ArcTimer <= 0.f)
		{
			RigHand.ArcTimer = 0.42f;
			URYTactileFX::Sound(this, WeldArcSound, ERYProcSfx::Arc, Tip, 0.45f, FMath::FRandRange(0.92f, 1.1f));
		}
		URYTactileFX::CameraTremor(Prisoner, 0.12f);
	}

	// the view: at the board of the task, leaning a little after the hand
	const FVector2D Lean = Task == RYRocket::TaskGauge ? FVector2D::ZeroVector : FVector2D(Work->HX, Work->HY) * ViewFollows;
	const FVector From = Rig.TransformPosition(ViewFrom[Task] + FVector(0.0, -Lean.X, Lean.Y) * 0.5);
	const FVector To = Rig.TransformPosition(OnBoard(Task, Lean.X, Lean.Y, 0.0));
	Tactile->LocalHoldCloseUp(From, (To - From).Rotation(), ViewFov);
}

void ARocketSiteBase::HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	const RYRocket::FLogic& Work = static_cast<const RYRocket::FLogic&>(Logic);
	if (!RigRoot || !Prisoner)
	{
		return;
	}
	const FTransform& Rig = RigRoot->GetComponentTransform();
	const FVector Front = RigRoot->GetForwardVector();
	const int32 Index = static_cast<int32>(Event.A);
	double X = 0, Y = 0;
	if (Event.Id >= RYRocket::EvBoltGrab && Event.Id <= RYRocket::EvBoltTight)
	{
		RYRocket::BoltAt(Work.Stage, Index, X, Y);
	}
	const FVector Bolt = Rig.TransformPosition(RocketRig::OnBoard(RYRocket::TaskBolts, X, Y, 3.0));
	const FVector Gauge = Rig.TransformPosition(RocketRig::DialCenter);
	auto Note = [this](const TCHAR* Text, ERYTactileHudTone Tone)
	{
		RigHand.Note = Text;
		RigHand.NoteTone = Tone;
		RigHand.NoteSeconds = 1.6f;
	};
	auto Play = [this](USoundBase* Asset, ERYProcSfx Sfx, const FVector& At, float Volume, float Pitch)
	{
		URYTactileFX::Sound(this, Asset, Sfx, At, Volume, Pitch);
	};
	switch (Event.Id)
	{
	case RYRocket::EvTaskStart:
		// the hand waits where the work begins
		RigHand.At = Index == RYRocket::TaskSeam ? FVector2D(-RYRocket::SeamHalf, RYRocket::SeamY(Work.Stage, -RYRocket::SeamHalf)) : FVector2D::ZeroVector;
		RigHand.NoteSeconds = 0.f;
		break;
	case RYRocket::EvTaskDone:
		Play(StepDoneSound, ERYProcSfx::Thud, Rig.TransformPosition(RocketRig::Boards[Work.Cur]), 0.8f, 1.1f);
		Note(TEXT("Tamam, parca yerinde!"), ERYTactileHudTone::Good);
		break;
	case RYRocket::EvBoltGrab:
		Play(nullptr, ERYProcSfx::Click, Bolt, 0.6f, 0.8f);
		break;
	case RYRocket::EvBoltTick:
		Play(RatchetSound, ERYProcSfx::Ratchet, Bolt, 0.55f, 0.85f + 0.35f * static_cast<float>(Work.Bolts[Index].Share()));
		URYTactileFX::CameraKick(Prisoner, FVector(0.12f, 0.f, 0.f), FRotator(0.f, 0.f, 0.12f));
		break;
	case RYRocket::EvBoltStrip:
		Play(BoltStripSound, ERYProcSfx::Crack, Bolt, 0.9f, 1.2f);
		Play(nullptr, ERYProcSfx::Squeak, Bolt, 0.6f, 0.8f);
		URYTactileFX::Burst(this, Bolt, Front, FRYBurstParams::Sparks(12), BoltStripFX);
		URYTactileFX::CameraKick(Prisoner, FVector(-1.5f, 0.4f, 0.f), FRotator(0.f, 0.f, 1.2f));
		Note(TEXT("Dis siyirdi! Geri cevir"), ERYTactileHudTone::Bad);
		break;
	case RYRocket::EvBoltFixed:
		Play(nullptr, ERYProcSfx::Click, Bolt, 0.8f, 1.2f);
		Note(TEXT("Dis duzeldi, yavas sik"), ERYTactileHudTone::Good);
		break;
	case RYRocket::EvBoltTight:
		Play(nullptr, ERYProcSfx::Thud, Bolt, 0.8f, 1.1f);
		Play(nullptr, ERYProcSfx::Click, Bolt, 0.9f, 0.7f);
		URYTactileFX::Burst(this, Bolt, Front, FRYBurstParams::Sparks(6));
		URYTactileFX::CameraKick(Prisoner, FVector(1.f, 0.f, 0.f), FRotator(0.f, 0.f, -0.6f));
		Note(TEXT("Siki!"), ERYTactileHudTone::Good);
		break;
	case RYRocket::EvBurn:
	{
		const RYRocket::FSeamPoint& P = Work.Seam[FMath::Clamp(Index, 0, RYRocket::NumSeam - 1)];
		const FVector Hole = Rig.TransformPosition(RocketRig::OnBoard(RYRocket::TaskSeam, P.X, P.Y, 1.0));
		Play(BoltStripSound, ERYProcSfx::Hiss, Hole, 0.8f, 1.3f);
		URYTactileFX::Burst(this, Hole, FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.2f, 0.2f, 0.2f), 6), WeldSmokeFX);
		URYTactileFX::CameraKick(Prisoner, FVector(-1.2f, 0.f, 0.3f));
		Note(TEXT("Delindi! Tek yerde durma"), ERYTactileHudTone::Bad);
		break;
	}
	case RYRocket::EvStroke:
		Play(FuelPumpSound, ERYProcSfx::Pump, Gauge, 0.6f, 0.85f + 0.5f * static_cast<float>(Work.Press));
		RigHand.Needle.Kick(0.35f);
		break;
	case RYRocket::EvBurst:
		Play(FuelOverflowSound, ERYProcSfx::Hiss, Gauge, 1.f, 0.8f);
		URYTactileFX::Burst(this, Rig.TransformPosition(RocketRig::Valve), FVector::UpVector, FRYBurstParams::Steam(12), FuelSteamFX);
		URYTactileFX::CameraKick(Prisoner, FVector(-2.f, 0.f, 0.f), FRotator(0.8f, 0.f, 0.f));
		Note(TEXT("Tisss! Fazla basinc"), ERYTactileHudTone::Bad);
		break;
	case RYRocket::EvRound:
		Play(nullptr, ERYProcSfx::Click, Gauge, 1.f, 0.9f);
		Play(FuelOverflowSound, ERYProcSfx::Hiss, Gauge, 0.4f, 1.3f);
		Note(TEXT("Oldu, simdi ikinci basinc"), ERYTactileHudTone::Good);
		break;
	default:
		break;
	}
}

bool ARocketSiteBase::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Local);
	const RYRocket::FLogic* Work = Tactile ? static_cast<const RYRocket::FLogic*>(Tactile->GetLocalTask()) : nullptr;
	Out.bThin = true;
	if (!Work)
	{
		return true;
	}
	auto Key = [&Out](const TCHAR* Cap, const TCHAR* Text, bool bNow = false) { Out.Controls.Emplace(FText::FromString(Cap), FText::FromString(Text), bNow); };
	FString Status;
	if (Work->Cur == RYRocket::TaskBolts)
	{
		int32 Tight = 0;
		for (const RYRocket::FBolt& Bolt : Work->Bolts)
		{
			Tight += Bolt.bDone ? 1 : 0;
		}
		Status = FString::Printf(TEXT("Civata %d/%d"), Tight, RYRocket::NumBolts);
		Key(TEXT("LMB"), TEXT("Civatayi tut"), Work->Held < 0);
		Key(TEXT("Mouse"), TEXT("Saat yonunde cevir, acele etme"), Work->Held >= 0);
	}
	else if (Work->Cur == RYRocket::TaskSeam)
	{
		double Filled = 0;
		for (const RYRocket::FSeamPoint& P : Work->Seam)
		{
			Filled += P.Fill;
		}
		Status = FString::Printf(TEXT("Dikis %%%d"), FMath::FloorToInt32(Filled * 100.0 / RYRocket::NumSeam));
		Key(TEXT("LMB"), TEXT("Basili tut: ark"), !Work->bArc);
		Key(TEXT("Mouse"), TEXT("Dikisi sabit hizla izle"), Work->bArc);
	}
	else
	{
		Status = FString::Printf(TEXT("Basinc %d/%d  -  yesilde %.1f sn"), Work->Round + 1, RYRocket::GaugeRounds, FMath::Max(0.0, RYRocket::GaugeHold - Work->InGreen));
		Out.StatusTone = Work->IsGreen() ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		Key(TEXT("LMB"), TEXT("Pompala, ibreyi yesilde tut"), !Work->bPumping && Work->Press < Work->Lo);
	}
	Key(TEXT("E"), TEXT("Birak"));
	if (RigHand.NoteSeconds > 0.f)
	{
		Status = RigHand.Note;
		Out.StatusTone = RigHand.NoteTone;
	}
	Out.Status = FText::FromString(Status);
	return true;
}

// ---------------------------------------------------------------------------------------------------------- the others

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
		return false; // the worker sees and hears his own copy of the work
	}
	FVector ViewLoc;
	FRotator ViewRot;
	Local->GetPlayerViewPoint(ViewLoc, ViewRot);
	return FVector::DistSquared(ViewLoc, RigRoot->GetComponentLocation()) < FMath::Square(RocketRig::PulseRadius);
}

void ARocketSiteBase::OnRep_WorkPulse()
{
	if (!ShowsWorkHere())
	{
		return;
	}
	const FTransform& Rig = RigRoot->GetComponentTransform();
	const FVector Out = RigRoot->GetForwardVector();
	const FVector Panel = Rig.TransformPosition(RocketRig::OnBoard(RYRocket::TaskBolts, 0.0, 0.0, 6.0));
	const double SeamX = FMath::FRandRange(-RYRocket::SeamHalf, RYRocket::SeamHalf);
	const FVector Seam = Rig.TransformPosition(RocketRig::OnBoard(RYRocket::TaskSeam, SeamX, RYRocket::SeamY(GetWorkStage(), SeamX), 1.5));
	const FVector Nozzle = Rig.TransformPosition(RocketRig::Valve);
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
