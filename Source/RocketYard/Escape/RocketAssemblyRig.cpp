// Rocket Yard - G-120: ARocketSiteBase as a station worked by hand (before: a 2D task screen, G-24): who is at it, the part each
// task that is done puts on the rocket (G-53: one task, one part), and the rig next to the console: a board with four bolts, a
// weld seam and a pressure gauge. The rules are in Escape/RocketAssemblyRules.h; the rig shows the worker his own copy of them
// close up, everyone else the tasks done and the sparks and sounds of the work. G-160: the lever, what is kept, the noise and the
// hush are in Escape/RocketCrew.cpp. G-173: every part has a task of its own (DT_RocketParts); all but bolts, seam and gauge lie on the
// middle board and are drawn by ARocketTaskView.
#include "Escape/RocketSiteBase.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "AI_And_Events/WatchRules.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Escape/RocketAssemblyRules.h"
#include "Escape/RocketRigHelper.h"
#include "Escape/RocketTaskView.h"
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
	constexpr float ViewFov = 64.f; // the cans on the upper beam are still in it
	constexpr float ViewFollows = 0.12f; // the view leans after the hand by this much
	// G-173: half of what has to be seen of each board (cm, to the side and up): on a screen that is less wide the view stands farther away
	const FVector2D ViewArea[RYRocket::TasksInStage] = { FVector2D(22.0, 18.0), FVector2D(31.0, 20.0), FVector2D(24.0, 24.0) };

	constexpr double HandScale = 1.8;   // cm per look unit
	constexpr double GripMin = 2.5, GripMax = 6; // how far the hand can be from the bolt it turns

	// The others hear and see the work at most this often (s), and only this near (cm)
	constexpr double PulseInterval = 0.25;
	constexpr float PulseRadius = 4000.f;

	/** G-160: seconds the worker's machine may take to learn that the lever was let go and to say so */
	constexpr double HelpGrace = 2.5;

	constexpr int32 BoltBoard = 0, MiddleBoard = 1, GaugeBoard = 2;
	/** G-173: the board a task (RYRocket::ETask) is worked on */
	constexpr int32 BoardOf(int32 Kind)
	{
		return Kind == RYRocket::TaskBolts ? BoltBoard : Kind == RYRocket::TaskGauge ? GaugeBoard : MiddleBoard;
	}

	/** A place on a board: Right and Up as the player sees it, Front out of the board (rig space) */
	FVector OnBoard(int32 Board, double Right, double Up, double Front)
	{
		return Boards[Board] + FVector(Front, -Right, Up);
	}

	/** G-173: where the view stands before a board on a screen that shows this much (FRocketFraming): on today's line, farther away if it has to */
	FVector ViewPoint(int32 Board, const FVector2D& Seen)
	{
		const FVector Line = ViewFrom[Board] - Boards[Board];
		const double Nearest = Line.Size();
		return Boards[Board] + Line * (FRocketFraming::Distance(ViewArea[Board], Seen, Nearest) / Nearest);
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
	SetRigWorker(Player);
	WorkBuilt = PartsBuilt;
	LastPulseTime = -100.0;
	ServerWork.Reset();
	WorkStart = FPlatformTime::Seconds();
	bTakeNextGame = true; // the session makes the server's copy of the work first
	const bool bBegan = URYTactileComponent::FindFor(Player)->ServerBeginSession(this);
	bTakeNextGame = false;
	if (!bBegan)
	{
		ServerWork.Reset();
		SetRigWorker(nullptr);
	}
}

void ARocketSiteBase::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	// RYRocket::EParam. A task whose part is not here is not played: the work ends before it
	WorkParams(FMath::Clamp(GetStageTasksDone(), 0, TasksPerStage - 1) + FMath::Max(1, CountPartsAtHand(PC)), Out);
}

void ARocketSiteBase::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!HasAuthority() || !PC || RigWorker.Get() != PC || PartsBuilt != WorkBuilt)
	{
		return;
	}
	// G-160: how loud that was
	const float Quieter = IsValid(RigHelper) && RigHelper->IsHelping() ? FRocketCrewRow::Get().HelpNoise : 1.f;
	if (Event.Id == RYRocket::EvMiss)
	{
		ServerNoise(FWatchRulesRow::Get().RocketMiss * Quieter);
	}
	else if (Event.Id == RYRocket::EvBoltTick || Event.Id == RYRocket::EvTick)
	{
		ServerNoise(FRocketCrewRow::Get().TurnNoise * Quieter);
	}
	else if (Event.Id == RYRocket::EvWork && FMath::RoundToInt(Event.A) != RYRocket::WorkBad)
	{
		ServerNoise(FWatchRulesRow::Get().RocketWork * Quieter);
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
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Roket %d/%d. Sıradaki parça: %s%s"), PartsBuilt, PartCount, *GetPartLabel(Next),
			HasPartReady(Next) ? TEXT("") : TEXT(" (kaçakçıdan al)"))), ENotifySeverity::Success);
	}
}

void ARocketSiteBase::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	// an old worker's late end must not free the rig under the next one
	if (HasAuthority() && RigWorker.Get() == PC)
	{
		ServerKeepWork(true);
		SetRigWorker(nullptr);
	}
}

void ARocketSiteBase::ServerCheckWorker()
{
	const APC_PrisonerController* PC = RigWorker.Get();
	URYTactileComponent* Tactile = PC ? URYTactileComponent::FindFor(PC) : nullptr;
	if (!Tactile || !Tactile->IsWorkingAt(this))
	{
		ServerKeepWork(true);
		SetRigWorker(nullptr); // the session ended somewhere else
	}
	else if (PartsBuilt != WorkBuilt)
	{
		Tactile->ServerEndSession(ERYTactileEndReason::Interrupted); // a part went on in another way meanwhile
	}
	else if (ServerWork && ServerWork->Outcome == 0
		&& ((ServerWork->bHelp && !(IsValid(RigHelper) && RigHelper->HelpedWithin(RocketRig::HelpGrace)))
			|| ServerWork->LastSetback > Hush.Setbacks // no honest machine names one that has not happened
			|| (ServerWork->LastSetback < Hush.Setbacks && FPlatformTime::Seconds() > SetbackDue)))
	{
		// G-160: his machine says nothing of a lever that nobody holds any more, or of what came loose: no work goes on like that
		Tactile->ServerEndSession(ERYTactileEndReason::Interrupted);
	}
}

void ARocketSiteBase::ServerEndRigSession(ERYTactileEndReason Reason)
{
	const APC_PrisonerController* PC = RigWorker.Get();
	SetRigWorker(nullptr); // first: TactileServerEnded has nothing left to do for this worker
	ServerWork.Reset();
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
	RigBench = Part(TEXT("RigBench"), TEXT("SM_Rig_Frame"), true); // new names: the map still knows the old grey boxes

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
	SeamPlates = Part(TEXT("WeldPlates"), TEXT("SM_Rig_WeldPlates"));
	SeamPlates->SetRelativeLocation(Boards[MiddleBoard]);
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
		BandMarks.Add(Mark);
	}
	DialNeedle = Part(TEXT("DialNeedle"), TEXT("SM_Rig_Needle"));
	DialNeedle->SetRelativeLocation(DialCenter + FVector(0.8f, 0.f, 0.f));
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
	// what is fitted and, G-160, how far the task at hand is
	TArray<float> Params;
	WorkParams(TasksPerStage, Params);
	if (!ShownWork)
	{
		ShownWork = MakeShared<RYRocket::FLogic>();
	}
	ShownWork->Start(1, std::vector<float>(Params.GetData(), Params.GetData() + Params.Num()));
	if (IsFinished() && ShownWork->Board)
	{
		for (double& Done : ShownWork->Board->Done) // G-173: the last part is on, so its task is done
		{
			Done = 1;
		}
		ShownWork->Board->Follow();
	}
	RigHand = FRocketRigHand();
	DrawRig(*ShownWork);
	MakeTaskView();
	if (IsValid(TaskView))
	{
		TaskView->ShowOthers(ShownWork);
	}
	if (ShownStage != ShownWork->Stage || !HasActorBegunPlay() || !URYTactileFX::ShowsCosmetics(this))
	{
		ShownStage = ShownWork->Stage;
		for (int32 i = 0; i < RYRocket::NumBolts; ++i)
		{
			ShownTurn[i] = ShownWork->Bolts[i].Share() * RYRocket::BoltAngle;
		}
	}
	bBoltsTurn = true;
	TurnShownBolts(0.f);
}

void ARocketSiteBase::OnRep_TaskLook()
{
	UpdateRig();
}

void ARocketSiteBase::MakeTaskView()
{
	if (IsValid(TaskView) || !HasActorBegunPlay() || !RigRoot || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	const FTransform Middle = FTransform(RocketRig::Boards[RocketRig::MiddleBoard]) * RigRoot->GetComponentTransform();
	TaskView = GetWorld()->SpawnActor<ARocketTaskView>(ARocketTaskView::StaticClass(), Middle, Params);
	if (TaskView)
	{
		TaskView->AttachToComponent(RigRoot, FAttachmentTransformRules::KeepWorldTransform);
	}
}

void ARocketSiteBase::TurnShownBolts(float DeltaSeconds)
{
	if (!bBoltsTurn || bWorksHere || !ShownWork)
	{
		return;
	}
	bBoltsTurn = false;
	for (int32 i = 0; i < RYRocket::NumBolts; ++i)
	{
		const RYRocket::FBolt& Bolt = ShownWork->Bolts[i];
		const double Goal = Bolt.Share() * RYRocket::BoltAngle;
		ShownTurn[i] = FMath::Abs(Goal - ShownTurn[i]) < 0.02 ? Goal : FMath::FInterpTo(ShownTurn[i], Goal, static_cast<double>(DeltaSeconds), 5.0);
		bBoltsTurn |= ShownTurn[i] != Goal;
		DrawBolt(i, ShownWork->Stage, Bolt.Rot + ShownTurn[i] - Goal, ShownTurn[i] / RYRocket::BoltAngle);
	}
}

void ARocketSiteBase::DrawBolt(int32 Index, int32 Stage, double Rot, double Share)
{
	using namespace RocketRig;
	if (!RigBolts.IsValidIndex(Index) || !BoltSeats.IsValidIndex(Index))
	{
		return;
	}
	double X, Y;
	RYRocket::BoltAt(Stage, Index, X, Y);
	BoltSeats[Index]->SetRelativeLocation(OnBoard(BoltBoard, X, Y, 0.0));
	RigBolts[Index]->SetRelativeLocationAndRotation(OnBoard(BoltBoard, X, Y, FMath::Lerp(BoltOut, BoltIn, static_cast<float>(Share))),
		FRotator(0.f, 0.f, -FMath::RadiansToDegrees(static_cast<float>(Rot)))); // clockwise for the player
}

void ARocketSiteBase::DrawRig(const RYRocket::FLogic& Work)
{
	using namespace RocketRig;
	if (bWorksHere) // the others: TurnShownBolts
	{
		for (int32 i = 0; i < RYRocket::NumBolts; ++i)
		{
			DrawBolt(i, Work.Stage, Work.Bolts[i].Rot, Work.Bolts[i].Share());
		}
	}
	SeamPlates->SetRelativeRotation(FRotator(0.f, 0.f, Work.Stage % 2 ? 180.f : 0.f)); // the same curve upside down (RYRocket::SeamY)
	const bool bSeamLies = !Work.Board; // G-173: else another task lies there
	SeamPlates->SetVisibility(bSeamLies);
	// G-160: each bead stands for the three or four points around it and is whole only when all of them are. The seam between the first
	// and the last place that was touched has to be closed: what is still open there glows, so nobody has to look for it
	bool bWhole[Beads] = {}, bBegun[Beads] = {};
	float Mean[Beads] = {};
	int32 FirstBegun = Beads, LastBegun = -1, NumWhole = 0;
	for (int32 i = 0; i < Beads; ++i)
	{
		const int32 From = i * (RYRocket::NumSeam - 1) / (Beads - 1);
		const int32 To = i == Beads - 1 ? RYRocket::NumSeam : (i + 1) * (RYRocket::NumSeam - 1) / (Beads - 1);
		bWhole[i] = true;
		for (int32 k = From; k < To; ++k)
		{
			bWhole[i] &= Work.Seam[k].Fill >= 1;
			bBegun[i] |= Work.Seam[k].Fill > 0.02;
			Mean[i] += static_cast<float>(Work.Seam[k].Fill) / (To - From);
		}
		NumWhole += bWhole[i] ? 1 : 0;
		if (bBegun[i])
		{
			FirstBegun = FMath::Min(FirstBegun, i);
			LastBegun = i;
		}
	}
	// nearly done, or nearly at an end: the end counts as well
	if (NumWhole > Beads * 2 / 3 || FirstBegun <= 2)
	{
		FirstBegun = 0;
	}
	if (NumWhole > Beads * 2 / 3 || LastBegun >= Beads - 3)
	{
		LastBegun = Beads - 1;
	}
	RigHand.Gaps = 0;
	bool bLastWasGap = false;
	for (int32 i = 0; i < WeldBeads.Num(); ++i)
	{
		const RYRocket::FSeamPoint& P = Work.Seam[i * (RYRocket::NumSeam - 1) / (Beads - 1)];
		UStaticMeshComponent* Bead = WeldBeads[i];
		const bool bMelts = Work.bArc && bBegun[i] && FMath::Square(P.X - Work.TX) + FMath::Square(P.Y - Work.TY) < FMath::Square(3.2);
		const bool bGap = !bWhole[i] && !bMelts && i >= FirstBegun && i <= LastBegun;
		RigHand.Gaps += bGap && !bLastWasGap ? 1 : 0;
		bLastWasGap = bGap;
		Bead->SetVisibility(bSeamLies && (bWhole[i] || bMelts || bGap));
		if (!Bead->IsVisible())
		{
			continue;
		}
		// each bead lies along the groove, no two the same
		const double Slope = (RYRocket::SeamY(Work.Stage, P.X + 0.3) - RYRocket::SeamY(Work.Stage, P.X - 0.3)) / 0.6;
		const FVector Size = bGap ? FVector(0.3, 1.0, 0.45) : FVector((bWhole[i] ? 1.0 : 0.35 + 0.45 * Mean[i]) * (i % 3 == 1 ? 1.08 : 1.0));
		Bead->SetRelativeLocationAndRotation(OnBoard(MiddleBoard, P.X, P.Y, 0.0),
			FRotator(0.f, 0.f, FMath::RadiansToDegrees(static_cast<float>(FMath::Atan(Slope)))));
		Bead->SetRelativeScale3D(Size);
		ShowBeadHeat(i, RigHand.Heat[i], bGap);
	}
	for (int32 i = 0; i < BandMarks.Num(); ++i)
	{
		const double At = FMath::Lerp(Work.Lo, Work.Hi, (i + 0.5) / BandMarks.Num());
		BandMarks[i]->SetRelativeRotation(FRotator(0.f, 0.f, -DialAngle(At)));
	}
	DialNeedle->SetRelativeRotation(FRotator(0.f, 0.f, -DialAngle(RigHand.Needle.Value)));
	PumpHandle->SetRelativeLocation(PumpTop - FVector(0.f, 0.f, RigHand.Pump * PumpStroke));
}

void ARocketSiteBase::ShowBeadHeat(int32 Index, float Heat, bool bGap)
{
	// a cold bead has the model's own material
	UStaticMeshComponent* Bead = WeldBeads[Index];
	const bool bGlows = Bead->GetNumOverrideMaterials() > 0;
	if ((Heat < 0.03f && !bGap) || !URYTactileFX::ShowsCosmetics(this))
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
		// a gap breathes for the worker: it is no hot metal, it is work left
		const float Breath = bWorksHere && GetWorld() ? 0.5f + 0.5f * FMath::Sin(static_cast<float>(FMath::Fmod(GetWorld()->GetTimeSeconds(), 100.0)) * 6.5f) : 0.4f;
		Glow->SetVectorParameterValue(TEXT("Color"), bGap ? FLinearColor(1.f, 0.14f, 0.02f) : RocketRig::HotColor(Heat));
		Glow->SetScalarParameterValue(TEXT("Glow"), bGap ? 0.9f + 3.f * Breath : 0.6f + 7.f * Heat * Heat);
	}
}

// ---------------------------------------------------------------------------------------------------------- the worker's own machine

TSharedPtr<FRYTaskLogic> ARocketSiteBase::MakeHandGame() const
{
	TSharedRef<RYRocket::FLogic> Work = MakeShared<RYRocket::FLogic>();
	if (bTakeNextGame)
	{
		// G-160: the server's copy. The site notes down how far it is, and lets it believe in a helper only if there is one
		bTakeNextGame = false;
		ServerWork = Work;
		Work->MayHelp = [Site = TWeakObjectPtr<const ARocketSiteBase>(this)]
		{
			const ARocketRigHelper* Helper = Site.IsValid() ? Site->GetRigHelper() : nullptr;
			return IsValid(Helper) && Helper->HelpedWithin(RocketRig::HelpGrace);
		};
	}
	return Work;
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
	ShownStage = -1;
	UpdateRig(); // G-173: the hands and tools on the middle board go with it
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
	FVector2D Hub = FVector2D::ZeroVector;
	bool bTurns = false;
	if (Work->Held >= 0)
	{
		// it pulls the spanner round: never far from the bolt, never on it
		RYRocket::BoltAt(Work->Stage, Work->Held, Hub.X, Hub.Y);
		bTurns = true;
	}
	else if (Work->HasBoard() && Work->Kind() == RYRocket::TaskValves)
	{
		// G-173: the same round a valve's wheel
		const RYRocket::FValves& Valves = static_cast<const RYRocket::FValves&>(*Work->Board);
		bTurns = Valves.Held >= 0;
		Hub = FVector2D(RYRocket::FValves::WheelX(FMath::Max(0, Valves.Held)), RYRocket::FValves::WheelY);
	}
	if (bTurns)
	{
		const FVector2D Arm = At - Hub;
		const double Length = Arm.Size();
		At = Length < 0.1 ? Hub + FVector2D(RocketRig::GripMin, 0.0) : Hub + Arm * (FMath::Clamp(Length, RocketRig::GripMin, RocketRig::GripMax) / Length);
	}
	At.X = FMath::Clamp(At.X, -34.0, 34.0);
	At.Y = FMath::Clamp(At.Y, -22.0, 22.0);
	return true;
}

void ARocketSiteBase::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	int32 Id = 0;
	switch (Action)
	{
	case ERYTactileAction::Press: Id = RYRocket::InDown; break;
	case ERYTactileAction::Release: Id = RYRocket::InUp; break;
	case ERYTactileAction::AltPress: Id = RYRocket::InAltDown; break; // G-173: the other hand
	case ERYTactileAction::AltRelease: Id = RYRocket::InAltUp; break;
	default: break;
	}
	if (!Tactile || Id == 0)
	{
		return;
	}
	const RYRocket::FLogic* Work = static_cast<const RYRocket::FLogic*>(Tactile->GetLocalTask());
	if (Work && Work->HasBoard() && Work->Kind() == RYRocket::TaskPanel && (Id == RYRocket::InDown || Id == RYRocket::InAltDown))
	{
		// G-173: whoever takes hold of the panel has his way up and down before him, wherever the hand was
		const RYRocket::FPanel& Panel = static_cast<const RYRocket::FPanel&>(*Work->Board);
		if (!Panel.bGrip[0] && !Panel.bGrip[1])
		{
			RigHand.At.Y = 0.0;
		}
	}
	Tactile->LocalTaskInput(Id, FMath::RoundToInt32(RigHand.At.X * 100.0), FMath::RoundToInt32(RigHand.At.Y * 100.0));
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
	// G-160: what the server says of the lever and of the hush goes into the work at a step of this machine's own, so that both copies
	// of the rules change at the same one
	if (const bool bHeld = IsValid(RigHelper) && RigHelper->IsHelping(); Work->bHelp != bHeld)
	{
		Tactile->LocalTaskInput(RYRocket::InHelp, bHeld ? 1 : 0, 0);
	}
	if (Work->LastSetback < Hush.Setbacks)
	{
		Tactile->LocalTaskInput(RYRocket::InSetback, Hush.Setbacks, 0);
	}
	const FTransform& Rig = RigRoot->GetComponentTransform();
	const int32 Kind = Work->Kind();
	const int32 Board = BoardOf(Kind);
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
	if (IsValid(TaskView))
	{
		TaskView->ShowWorker(*Work, DeltaSeconds);
	}

	// the tool in the hand
	const bool bBolts = Kind == RYRocket::TaskBolts && Work->DoneT <= 0, bSeam = Kind == RYRocket::TaskSeam && Work->DoneT <= 0;
	WorkSpanner->SetVisibility(bBolts);
	WorkTorch->SetVisibility(bSeam);
	if (bBolts)
	{
		FVector At = OnBoard(Board, Work->HX, Work->HY, BoltOut + 7.f);
		if (Work->Held >= 0)
		{
			double X, Y;
			RYRocket::BoltAt(Work->Stage, Work->Held, X, Y);
			At = OnBoard(Board, X, Y, FMath::Lerp(BoltOut, BoltIn, static_cast<float>(Work->Bolts[Work->Held].Share())) + HeadMiddle);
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
		WorkTorch->SetRelativeLocation(OnBoard(Board, Work->TX, Work->TY, Work->bArc ? 1.6 : 4.0) + Shake);
	}
	RigHand.bToolOut = bBolts || bSeam;

	if (Work->bArc)
	{
		RigHand.SparkTimer -= DeltaSeconds;
		RigHand.ArcTimer -= DeltaSeconds;
		const FVector Tip = Rig.TransformPosition(OnBoard(Board, Work->TX, Work->TY, 1.2));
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
	const bool bLeans = Kind != RYRocket::TaskGauge && Kind != RYRocket::TaskPanel && Kind != RYRocket::TaskHoist;
	const FVector2D Lean = bLeans ? FVector2D(Work->HX, Work->HY) * ViewFollows : FVector2D::ZeroVector;
	const FVector From = Rig.TransformPosition(ViewPoint(Board, FRocketFraming::OnScreenOf(Tactile, ViewFov)) + FVector(0.0, -Lean.X, Lean.Y) * 0.5);
	const FVector To = Rig.TransformPosition(OnBoard(Board, Lean.X, Lean.Y, 0.0));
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
	const FVector Bolt = Rig.TransformPosition(RocketRig::OnBoard(RocketRig::BoltBoard, X, Y, 3.0));
	const FVector Here = Rig.TransformPosition(RocketRig::Boards[RocketRig::BoardOf(Work.Kind())]);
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
	// G-173: the bits of a puff are opaque; so close to the eye they stay small, or they cover the board
	auto Near = [](FRYBurstParams Puff)
	{
		Puff.Count *= 2;
		Puff.SizeCm = 0.7f;
		Puff.EndSizeScale = 1.8f;
		Puff.Life = 0.7f;
		return Puff;
	};
	switch (Event.Id)
	{
	case RYRocket::EvTaskStart:
		// the hand waits where the work begins
		RigHand.At = Work.Kinds[FMath::Clamp(Index, 0, RYRocket::TasksInStage - 1)] == RYRocket::TaskSeam ? FVector2D(-RYRocket::SeamHalf, RYRocket::SeamY(Work.Stage, -RYRocket::SeamHalf)) : FVector2D::ZeroVector;
		RigHand.NoteSeconds = 0.f;
		break;
	case RYRocket::EvTaskDone:
		Play(StepDoneSound, ERYProcSfx::Thud, Here, 0.8f, 1.1f);
		Note(TEXT("Tamam, parça yerinde!"), ERYTactileHudTone::Good);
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
		Note(TEXT("Diş sıyırdı! Geri çevir."), ERYTactileHudTone::Bad);
		break;
	case RYRocket::EvBoltFixed:
		Play(nullptr, ERYProcSfx::Click, Bolt, 0.8f, 1.2f);
		Note(TEXT("Diş düzeldi, yavaş sık."), ERYTactileHudTone::Good);
		break;
	case RYRocket::EvBoltTight:
		Play(nullptr, ERYProcSfx::Thud, Bolt, 0.8f, 1.1f);
		Play(nullptr, ERYProcSfx::Click, Bolt, 0.9f, 0.7f);
		URYTactileFX::Burst(this, Bolt, Front, FRYBurstParams::Sparks(6));
		URYTactileFX::CameraKick(Prisoner, FVector(1.f, 0.f, 0.f), FRotator(0.f, 0.f, -0.6f));
		Note(TEXT("Sıkı!"), ERYTactileHudTone::Good);
		break;
	case RYRocket::EvBurn:
	{
		const RYRocket::FSeamPoint& P = Work.Seam[FMath::Clamp(Index, 0, RYRocket::NumSeam - 1)];
		const FVector Hole = Rig.TransformPosition(RocketRig::OnBoard(RocketRig::MiddleBoard, P.X, P.Y, 1.0));
		Play(BoltStripSound, ERYProcSfx::Hiss, Hole, 0.8f, 1.3f);
		URYTactileFX::Burst(this, Hole, FVector::UpVector, Near(FRYBurstParams::Smoke(FLinearColor(0.2f, 0.2f, 0.2f), 6)), WeldSmokeFX);
		URYTactileFX::CameraKick(Prisoner, FVector(-1.2f, 0.f, 0.3f));
		Note(TEXT("Delindi! Tek yerde durma."), ERYTactileHudTone::Bad);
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
		Note(TEXT("Tısss! Fazla basınç."), ERYTactileHudTone::Bad);
		break;
	case RYRocket::EvRound:
		Play(nullptr, ERYProcSfx::Click, Gauge, 1.f, 0.9f);
		Play(FuelOverflowSound, ERYProcSfx::Hiss, Gauge, 0.4f, 1.3f);
		Note(TEXT("Oldu, şimdi ikinci basınç."), ERYTactileHudTone::Good);
		break;
	case RYRocket::EvHelp:
		Play(nullptr, Index ? ERYProcSfx::Ratchet : ERYProcSfx::Squeak, Rig.TransformPosition(ARocketRigHelper::PlaceAtRig + FVector(0.f, 0.f, 90.f)), 0.5f, 0.8f);
		Note(Index ? TEXT("Kol tutuluyor, hızlan!") : TEXT("Kol boşaldı, yavaş!"), Index ? ERYTactileHudTone::Good : ERYTactileHudTone::Warn);
		break;
	case RYRocket::EvSetback:
		Play(BoltStripSound, ERYProcSfx::Crack, Here, 1.f, 0.7f);
		URYTactileFX::Burst(this, Here, Front, Near(FRYBurstParams::Smoke(FLinearColor(0.3f, 0.27f, 0.24f), 8)));
		URYTactileFX::CameraKick(Prisoner, FVector(-1.6f, 0.f, 0.8f), FRotator(0.f, 0.f, 1.4f));
		Note(TEXT("Sarsıntı işin yarısını söktü!"), ERYTactileHudTone::Bad);
		break;
	default:
		if (Event.Id >= RYRocket::EvPiece && IsValid(TaskView)) // G-173
		{
			FString Text;
			ERYTactileHudTone Tone = ERYTactileHudTone::Neutral;
			TaskView->TaskEvent(Prisoner, Event, Work, Text, Tone);
			if (!Text.IsEmpty())
			{
				Note(*Text, Tone);
			}
		}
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
	if (RYRocket::IsBoardTask(Work->Kind()))
	{
		ARocketTaskView::TaskHud(*Work, Out, Status); // G-173
	}
	else if (Work->Kind() == RYRocket::TaskBolts)
	{
		int32 Tight = 0;
		for (const RYRocket::FBolt& Bolt : Work->Bolts)
		{
			Tight += Bolt.bDone ? 1 : 0;
		}
		Out.TallyDone = Tight;
		Out.TallyOf = RYRocket::NumBolts;
		Status = TEXT("Cıvataları sık");
		Key(TEXT("LMB"), TEXT("Cıvatayı tut"), Work->Held < 0);
		Key(TEXT("Mouse"), Work->bHelp ? TEXT("Saat yönünde çevir") : TEXT("Saat yönünde çevir, acele etme"), Work->Held >= 0);
	}
	else if (Work->Kind() == RYRocket::TaskSeam)
	{
		double Filled = 0;
		for (const RYRocket::FSeamPoint& P : Work->Seam)
		{
			Filled += P.Fill;
		}
		// never 100 while something is open; the torch down and holes left: say so
		const int32 Percent = FMath::Min(99, FMath::FloorToInt32(Filled * 100.0 / RYRocket::NumSeam));
		Status = !Work->bArc && RigHand.Gaps > 0 && Percent > 50 ? FString::Printf(TEXT("Dikişte %d boşluk kaldı"), RigHand.Gaps) : FString::Printf(TEXT("Dikiş %%%d"), Percent);
		Key(TEXT("LMB"), TEXT("Basılı tut: ark"), !Work->bArc);
		Key(TEXT("Mouse"), TEXT("Dikişi sabit hızla izle"), Work->bArc);
	}
	else
	{
		Out.TallyDone = Work->Round + (Work->DoneT > 0 ? 1 : 0);
		Out.TallyOf = RYRocket::GaugeRounds;
		Status = FString::Printf(TEXT("Yeşilde %.1f sn tut"), FMath::Max(0.0, RYRocket::GaugeHold - Work->InGreen));
		Out.StatusTone = Work->IsGreen() ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		Key(TEXT("LMB"), TEXT("Pompala, ibreyi yeşilde tut"), !Work->bPumping && Work->Press < Work->Lo);
	}
	Key(TEXT("E"), TEXT("Bırak"));
	if (RigHand.NoteSeconds > 0.f)
	{
		Status = RigHand.Note;
		Out.StatusTone = RigHand.NoteTone;
	}
	if (IsHushed())
	{
		Status = Hush.Phase == ERYHush::Knock ? TEXT("Duydu! Kıpırdama.") : TEXT("Sus! Kıpırdama.");
		Out.StatusTone = Hush.Phase == ERYHush::Knock ? ERYTactileHudTone::Bad : ERYTactileHudTone::Warn;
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
	const FVector Panel = Rig.TransformPosition(RocketRig::OnBoard(RocketRig::BoltBoard, 0.0, 0.0, 6.0));
	const double SeamX = FMath::FRandRange(-RYRocket::SeamHalf, RYRocket::SeamHalf);
	const FVector Seam = Rig.TransformPosition(RocketRig::OnBoard(RocketRig::MiddleBoard, SeamX, RYRocket::SeamY(GetWorkStage(), SeamX), 1.5));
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
	default:
		if (IsValid(TaskView)) // G-173: the middle board
		{
			TaskView->TaskPulse(WorkPulse.Kind);
		}
		break;
	}
}

// ---------------------------------------------------------------------------------------------------------- pictures

FTransform ARocketSiteBase::Debug_PoseTask(FName Task, int32 Stage, float Seconds, float ScreenAspect)
{
	int32 Kind = 0;
	for (int32 k = 0; k < RYRocket::NumTasks; ++k)
	{
		Kind = Task == FName(RYRocket::TaskName(k)) ? k : Kind;
	}
	// the task alone, in the middle of its stage; the bot is the hand
	TSharedRef<RYRocket::FLogic> Work = MakeShared<RYRocket::FLogic>();
	Work->Start(1, { static_cast<float>(Stage), 1.f, 2.f, 0.f, 0.f, 0.f, 0.f, static_cast<float>(RYRocket::TaskBolts + 1), static_cast<float>(Kind + 1), static_cast<float>(RYRocket::TaskGauge + 1), 5.f });
	for (int32 Steps = FMath::RoundToInt32(Seconds * 60.f); Steps > 0 && Work->Outcome == 0; --Steps)
	{
		Work->Step();
		std::vector<FRYTaskInput> Moves;
		Work->Bot(Moves);
		for (FRYTaskInput& In : Moves)
		{
			In.Step = Work->StepIndex;
			Work->Input(In);
		}
		Work->Events.clear();
	}
	bWorksHere = true;
	RigHand = FRocketRigHand();
	RigHand.Needle.Snap(static_cast<float>(Work->Press));
	DrawRig(*Work);
	bWorksHere = false;
	if (!IsValid(TaskView))
	{
		TaskView = GetWorld()->SpawnActor<ARocketTaskView>();
		TaskView->AttachToComponent(RigRoot, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		TaskView->SetActorRelativeLocation(RocketRig::Boards[RocketRig::MiddleBoard]);
	}
	for (int32 i = 0; i < 40; ++i)
	{
		TaskView->ShowWorker(*Work, 1.f / 60.f);
	}
	const int32 Board = RocketRig::BoardOf(Kind);
	const FVector From = RocketRig::ViewPoint(Board, FRocketFraming::HalfView(RocketRig::ViewFov, ScreenAspect, true));
	return FTransform((RocketRig::Boards[Board] - From).Rotation(), From) * RigRoot->GetComponentTransform();
}
