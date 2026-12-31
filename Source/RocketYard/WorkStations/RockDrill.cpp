#include "WorkStations/RockDrill.h"

#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/ShapeComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandRig.h"
#include "Player/RYHandPoses.h"
#include "Player/RYSmokeField.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyCaveLayout.h"
#include "WorkStations/OddityLocal.h"

namespace DrillLocal
{
	// On the model: +X = where the bit points, the origin between its feet
	constexpr double BitTip = 74.0, BitHeight = 27.0;
	const FVector Bar(-65.5, 0.0, 32.5);
	constexpr double GripSide = 27.5;
	const FVector Exhaust(-20.0, 19.5, 50.0);
	const FVector CordMouth(-27.0, -12.8, 33.0);
	/** Where the cord's handle is when the arm is stretched */
	const FVector CordPulled(-62.0, -28.0, 66.0);
	/** How far behind the bar they stand, and how far apart */
	constexpr double StandBack = 38.0, StandSide = 38.0;
	/** The bit is so deep in the stone at the start, and goes so much deeper */
	constexpr double DeepAtFirst = 2.0, Deeper = 33.0;
	double DeepIn(const AHardStone* Stone) { return DeepAtFirst + Deeper * Stone->GetCrack(); }
	/** The eyes go along only so far: the machine is seen moving away from him, into the stone. Of two both go along, or the head of one is in the way */
	constexpr double EyesFollow = 0.4;
	constexpr double SetReach = 270.0;
	constexpr float SlipSteps = 80.f;
	/** What one unit of the look turns the view (the engine's own scale) */
	constexpr float LookDegrees = 2.5f;
	const FLinearColor StoneDust(0.30f, 0.31f, 0.34f);

	const TCHAR* TearText = TEXT("Matkap elinden kurtuldu! Yakala!");

	/** From the exhaust: a soft cloud */
	void Puff(const AActor* Of, const FVector& At, const FVector& Way, float Grey, float Big, float Dense)
	{
		if (ARYSmokeField* Field = ARYSmokeField::Get(Of))
		{
			FRYSmokePuff P;
			P.At = At;
			P.Speed = Way * FMath::FRandRange(70.f, 110.f) + FMath::VRand() * 12.f;
			P.Rise = 24.f;
			P.Waver = 6.f;
			P.Size = 6.f * Big;
			P.EndSize = 46.f * Big;
			P.Life = FMath::FRandRange(1.3f, 1.9f);
			P.Opacity = Dense;
			P.Tint = FLinearColor(Grey, Grey, Grey * 1.04f);
			Field->Add(P);
		}
	}

	/** They come many times in a second: their light must not add up */
	FRYBurstParams FewSparks(int32 Count, bool bLight)
	{
		FRYBurstParams P = FRYBurstParams::Sparks(Count);
		P.LightIntensity = bLight ? 420.f : 0.f;
		return P;
	}

	ACH_Prisoner* PawnOf(const APC_PrisonerController* PC) { return PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr; }
}

using namespace DrillLocal;

// =====================================================================================================================
// The fight
// =====================================================================================================================

const FRYDrillRules& FRYDrillRules::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_RockDrill.DT_RockDrill"));
	}
	const UDataTable* Table = Kept.Get();
	const FRYDrillRules* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FRYDrillRules>(TEXT("Default"), TEXT("RockDrill"), false) : nullptr;
	static const FRYDrillRules Built;
	return Row ? *Row : Built;
}

void FRYDrillFight::Begin(const FRYDrillRules& Rules, float CrackSoFar, int32 Seed)
{
	*this = FRYDrillFight();
	Rand.Initialize(Seed);
	Crack = CrackSoFar;
	PhaseLeft = Rand.FRandRange(Rules.CalmLeast, Rules.CalmMost);
}

ERYDrillEnd FRYDrillFight::Step(const FRYDrillRules& Rules, float Seconds, bool bGas, float PushA, float PushB, int32 Crew)
{
	const bool bTwo = Crew > 1;
	// ---- calm, a warning, a rage. Without gas it does not get any angrier
	if (Phase != ERYDrillPhase::Calm || bGas)
	{
		PhaseLeft -= Seconds;
	}
	if (PhaseLeft <= 0.f)
	{
		switch (Phase)
		{
		case ERYDrillPhase::Calm: Phase = ERYDrillPhase::Warn; PhaseLeft = Rules.WarnSeconds; break;
		case ERYDrillPhase::Warn: Phase = ERYDrillPhase::Rage; PhaseLeft = Rand.FRandRange(Rules.RageLeast, Rules.RageMost); break;
		default:                  Phase = ERYDrillPhase::Calm; PhaseLeft = Rand.FRandRange(Rules.CalmLeast, Rules.CalmMost); break;
		}
	}
	const bool bRage = Phase == ERYDrillPhase::Rage;

	// ---- it kicks to one side for a moment, sooner to the one it leans to already
	KickLeft -= Seconds;
	if (KickLeft <= 0.f)
	{
		KickLeft = Rand.FRandRange(Rules.KickEveryLeast, FMath::Max(Rules.KickEveryLeast, Rules.KickEveryMost));
		const float Side = Rand.FRand() < 0.5f + 0.15f * FMath::Clamp(Slip * 2.f, -1.f, 1.f) ? 1.f : -1.f;
		Kick = Side * Rules.KickSpeed * Rand.FRandRange(0.55f, 1.f);
	}
	Slip += Kick * Seconds * (bRage ? (bGas ? Rules.KickInRage : Rules.KickHeldRage) : (bGas ? 1.f : Rules.KickIdle));

	// ---- the hands
	const float Each = bTwo ? Rules.PushOfTwo : 1.f;
	Slip = FMath::Clamp(Slip + (PushA + PushB) * Each, -1.35f, 1.35f);
	const float Forgets = FMath::Exp(-Seconds * 5.f);
	Lately[0] = Lately[0] * Forgets + PushA;
	Lately[1] = Lately[1] * Forgets + PushB;

	float Drain = 0.f;
	Drain += bGas && bRage ? Rules.DrainRage : 0.f;
	Drain += FMath::Abs(Slip) >= 1.f ? Rules.DrainSlip : 0.f;
	Drain *= bTwo ? Rules.DrainOfTwo : 1.f;
	Drain += bTwo && Lately[0] * Lately[1] < 0.f && FMath::Min(FMath::Abs(Lately[0]), FMath::Abs(Lately[1])) > 0.25f ? Rules.DrainAgainst : 0.f;
	Grip = FMath::Clamp(Grip + (Drain > 0.f ? -Drain : Rules.Recover) * Seconds, 0.f, 1.f);
	if (Grip <= 0.f)
	{
		return ERYDrillEnd::Torn;
	}
	if (bGas && !bRage)
	{
		Crack = FMath::Min(1.f, Crack + Seconds * Bite(Rules) / FMath::Max(1.f, Rules.CrackSeconds));
	}
	return Crack >= 1.f ? ERYDrillEnd::Split : ERYDrillEnd::None;
}

// =====================================================================================================================
// The stone
// =====================================================================================================================

AHardStone::AHardStone()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetNetUpdateFrequency(10.f);
	Foot = CreateDefaultSubobject<USceneComponent>(TEXT("Foot"));
	SetRootComponent(Foot);
	auto Part = [this](const TCHAR* Name, UStaticMesh* Mesh, bool bBody)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Foot);
		C->SetStaticMesh(Mesh);
		C->SetCanEverAffectNavigation(false);
		if (bBody)
		{
			C->SetCollisionProfileName(TEXT("BlockAllDynamic"));
			C->SetCollisionObjectType(ECC_WorldStatic);
		}
		else
		{
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCastShadow(false);
		}
		return C;
	};
	static ConstructorHelpers::FObjectFinder<UStaticMesh> LeftFinder(TEXT("/Game/Art/Props/Drill/SM_Drill_HardStone_L.SM_Drill_HardStone_L"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> RightFinder(TEXT("/Game/Art/Props/Drill/SM_Drill_HardStone_R.SM_Drill_HardStone_R"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CrackFinder(TEXT("/Game/Art/Props/Drill/SM_Drill_HardStone_Crack.SM_Drill_HardStone_Crack"));
	HalfLeft = Part(TEXT("HalfLeft"), LeftFinder.Object, true);
	HalfRight = Part(TEXT("HalfRight"), RightFinder.Object, true);
	CrackLine = Part(TEXT("CrackLine"), CrackFinder.Object, false);
}

void AHardStone::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AHardStone, Crack);
	DOREPLIFETIME(AHardStone, bSplit);
}

void AHardStone::BeginPlay()
{
	Super::BeginPlay();
	if (URYTactileFX::ShowsCosmetics(this) && CrackLine->GetStaticMesh())
	{
		CrackLook = CrackLine->CreateDynamicMaterialInstance(0);
	}
	ShownCrack = GetCrack();
	Apart = bSplit ? 1.f : 0.f; // who comes later finds it as it lies
	bShownSplit = bSplit;
	PlaceHalves();
}

FVector AHardStone::GetHole() const { return GetActorTransform().TransformPosition(FVector(HoleOut, 0.0, HoleHeight)); }

void AHardStone::SetCrack(float Part)
{
	const uint8 New = static_cast<uint8>(FMath::RoundToInt(FMath::Clamp(Part, 0.f, 1.f) * 255.f));
	if (New != Crack)
	{
		Crack = New;
	}
}

void AHardStone::Split()
{
	Crack = 255;
	bSplit = true;
	ForceNetUpdate();
	OnRep_State();
}

void AHardStone::OnRep_State()
{
	if (!bSplit || bShownSplit || !HasActorBegunPlay())
	{
		return;
	}
	bShownSplit = true;
	const FVector Middle = GetActorTransform().TransformPosition(FVector(30.0, 0.0, 80.0));
	URYTactileFX::Burst(this, Middle, FVector::UpVector, FRYBurstParams::Dust(StoneDust, 22));
	URYTactileFX::Burst(this, Middle, GetActorForwardVector(), FRYBurstParams::Chips(StoneDust, 18));
	URYTactileFX::ShakeNearby(this, Middle, 900.f, 0.9f);
	if (USoundBase* Break = URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SC_Mine_RockBreak.SC_Mine_RockBreak")))
	{
		URYTactileFX::Sound(this, Break, ERYProcSfx::None, Middle, 1.f, 0.8f);
	}
}

void AHardStone::PlaceHalves()
{
	// Each one leans over its own outer lower edge and slides aside
	const double Way = Apart * Apart;
	for (int32 i = 0; i < 2; ++i)
	{
		const double Side = i == 0 ? -1.0 : 1.0;
		const FVector Edge(0.0, Side * 46.0, 0.0);
		const double Lean = FMath::DegreesToRadians(27.0 * Way);
		const FQuat Turn = FQuat::FindBetweenNormals(FVector::UpVector, FVector(0.0, Side * FMath::Sin(Lean), FMath::Cos(Lean)));
		(i == 0 ? HalfLeft : HalfRight)->SetRelativeTransform(FTransform(-Edge) * FTransform(Turn, Edge + FVector(0.0, Side * 24.0 * Way, -3.0 * Way)));
	}
	CrackLine->SetVisibility(!bSplit);
}

void AHardStone::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bSplit && Apart < 1.f)
	{
		Apart = FMath::Min(1.f, Apart + DeltaSeconds / 0.65f);
		PlaceHalves();
	}
	if (CrackLook && !bSplit)
	{
		const float Before = ShownCrack;
		ShownCrack = FMath::FInterpTo(ShownCrack, GetCrack(), DeltaSeconds, 5.f);
		if (Before != ShownCrack || Heat > 0.f)
		{
			CrackLook->SetScalarParameterValue(TEXT("Heat"), Heat);
		}
		CrackLook->SetScalarParameterValue(TEXT("Reveal"), 0.09f + 0.93f * ShownCrack);
		Heat = FMath::Max(0.f, Heat - DeltaSeconds * 1.5f);
	}
}

FText AHardStone::GetInteractPrompt_Implementation() const
{
	return bSplit ? FText::GetEmpty() : FText::FromString(TEXT("SERT TAŞ: MATKAP İSTER"));
}

void AHardStone::HandlePickaxeHit(ACH_Prisoner* Miner, const FVector& At)
{
	// Who, how far, how often: the server's own swing of the pick found it
	if (!HasAuthority() || bSplit)
	{
		return;
	}
	Multicast_Sparks(At);
	if (const double Now = GetWorld()->GetTimeSeconds(); Now >= NextTell)
	{
		NextTell = Now + 4.0;
		OddLocal::Tell(Miner, TEXT("Kazma bunu kırmaz. Çatlağına matkabı daya."), ENotifySeverity::Warning);
	}
}

void AHardStone::Multicast_Sparks_Implementation(FVector_NetQuantize At)
{
	URYTactileFX::Burst(this, At, (FVector(At) - GetActorLocation()).GetSafeNormal2D(), FRYBurstParams::Sparks(9));
}

AHardStone* AHardStone::InReach(const ACH_Prisoner* Prisoner)
{
	AHardStone* Found = nullptr;
	double Best = SetReach;
	if (Prisoner && Prisoner->GetWorld())
	{
		const FVector Me = Prisoner->GetActorLocation();
		for (TActorIterator<AHardStone> It(Prisoner->GetWorld()); It; ++It)
		{
			const FVector To = It->GetHole() - Me;
			if (!It->IsSplit() && To.Size2D() < Best && FMath::Abs(To.Z) < 160.0
				&& FVector::DotProduct(To.GetSafeNormal2D(), Prisoner->GetActorForwardVector()) > 0.3 // he looks at it
				&& FVector::DotProduct(To.GetSafeNormal2D(), It->GetActorForwardVector()) < 0.2) // and stands before it, not behind
			{
				Best = To.Size2D();
				Found = *It;
			}
		}
	}
	return Found;
}

// =====================================================================================================================
// The machine: every machine
// =====================================================================================================================

ARockDrill::ARockDrill(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	auto Part = [this](const TCHAR* Name, UStaticMesh* Mesh)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Visual);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		return C;
	};
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BitFinder(TEXT("/Game/Art/Props/Drill/SM_Drill_RockDrill_Bit.SM_Drill_RockDrill_Bit"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CordFinder(TEXT("/Game/Art/Props/Drill/SM_Drill_RockDrill_Cord.SM_Drill_RockDrill_Cord"));
	Bit = Part(TEXT("Bit"), BitFinder.Object);
	Cord = Part(TEXT("Cord"), CordFinder.Object);
	Cord->SetRelativeLocation(CordMouth);

	static ConstructorHelpers::FObjectFinder<USoundAttenuation> NearFinder(TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits"));
	auto Loop = [this](const TCHAR* Name, USoundBase* Sound)
	{
		UAudioComponent* C = CreateDefaultSubobject<UAudioComponent>(Name);
		C->SetupAttachment(Visual);
		C->SetSound(Sound);
		C->AttenuationSettings = NearFinder.Object;
		C->bAutoActivate = false;
		return C;
	};
	// Real recordings of a petrol engine, played deeper than the chain saw they were made of
	static ConstructorHelpers::FObjectFinder<USoundBase> MotorFinder(TEXT("/Game/Audio/Player/SFX_ChainSaw_Free_Loop.SFX_ChainSaw_Free_Loop"));
	static ConstructorHelpers::FObjectFinder<USoundBase> GrindFinder(TEXT("/Game/Audio/Player/SFX_ChainSaw_Cut_Loop.SFX_ChainSaw_Cut_Loop"));
	static ConstructorHelpers::FObjectFinder<USoundBase> StartFinder(TEXT("/Game/Audio/Player/SFX_ChainSaw_Start.SFX_ChainSaw_Start"));
	static ConstructorHelpers::FObjectFinder<USoundBase> StopFinder(TEXT("/Game/Audio/Player/SFX_ChainSaw_Stop.SFX_ChainSaw_Stop"));
	Motor = Loop(TEXT("Motor"), MotorFinder.Object);
	Grind = Loop(TEXT("Grind"), GrindFinder.Object);
	StartSound = StartFinder.Object;
	StopSound = StopFinder.Object;
}

void ARockDrill::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARockDrill, Mode);
	DOREPLIFETIME(ARockDrill, Stone);
	DOREPLIFETIME(ARockDrill, CrewLeft);
	DOREPLIFETIME(ARockDrill, CrewRight);
	DOREPLIFETIME(ARockDrill, bMotor);
	DOREPLIFETIME(ARockDrill, bGas);
	DOREPLIFETIME(ARockDrill, Pulls);
	DOREPLIFETIME(ARockDrill, Slip);
	DOREPLIFETIME(ARockDrill, Phase);
}

void ARockDrill::EndPlay(const EEndPlayReason::Type Reason)
{
	if (HasAuthority() && Reason == EEndPlayReason::Destroyed)
	{
		Mode = ERYDrillMode::Idle;
		EndSessions(ERYTactileEndReason::Interrupted);
	}
	Super::EndPlay(Reason);
}

int32 ARockDrill::NumCrew() const { return (IsValid(CrewLeft.Get()) ? 1 : 0) + (IsValid(CrewRight.Get()) ? 1 : 0); }

void ARockDrill::OnRep_Mode()
{
	// Whoever is thrown aside by it is not to stand on it or stick in it
	Body->SetCollisionResponseToChannel(ECC_Pawn, Mode == ERYDrillMode::Wild || !Info.bBlocksPeople ? ECR_Ignore : ECR_Block);
	Wake();
}

void ARockDrill::OnRep_Pulls()
{
	if (Pulls == 0 || Pulls == ShownPulls)
	{
		ShownPulls = Pulls;
		return;
	}
	ShownPulls = Pulls;
	CordOut = 1.f;
	Wake();
	const FVector At = MachineAt().TransformPosition(CordMouth);
	const bool bStarts = Pulls >= FRYDrillRules::Get().PullsToStart;
	URYTactileFX::Sound(this, bStarts ? StartSound : StopSound, ERYProcSfx::None, At, bStarts ? 0.8f : 0.4f, bStarts ? 0.72f : 0.95f + 0.1f * Pulls);
	for (int32 i = 0; i < (bStarts ? 6 : 2) && URYTactileFX::ShowsCosmetics(this); ++i)
	{
		Puff(this, MachineAt().TransformPosition(Exhaust), FVector::UpVector, 0.5f, bStarts ? 1.2f : 0.8f, 0.5f);
	}
}

FTransform ARockDrill::MachineAt() const
{
	if (Mode == ERYDrillMode::Set && IsValid(Stone))
	{
		// Straight into the hole; it goes in deeper with the crack
		const FVector Out = Stone->GetActorForwardVector();
		const double Tip = BitTip - DeepIn(Stone);
		return FTransform((-Out).Rotation(), Stone->GetHole() + Out * Tip - FVector(0.0, 0.0, BitHeight));
	}
	return FTransform(Underside()) * GetActorTransform();
}

void ARockDrill::Tick(float DeltaSeconds)
{
	if (Mode != ERYDrillMode::Idle || CordOut > 0.f || Rev > 0.02f)
	{
		AwakeUntil = FMath::Max(AwakeUntil, GetWorld()->GetTimeSeconds() + 0.5);
	}
	Super::Tick(DeltaSeconds);
	if (!IsActorBeingDestroyed() && URYTactileFX::ShowsCosmetics(this))
	{
		ShowMachine(DeltaSeconds);
		ShowSound(DeltaSeconds);
		ShowHands();
	}
}

void ARockDrill::ShowMachine(float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const FRYDrillRules& Rules = FRYDrillRules::Get();
	const bool bRage = Phase == static_cast<uint8>(ERYDrillPhase::Rage), bWarn = Phase == static_cast<uint8>(ERYDrillPhase::Warn);
	const bool bWild = Mode == ERYDrillMode::Wild;

	// ---- the turning bit and the cord
	Turning = FMath::FInterpTo(Turning, bMotor ? (bGas || bWild ? 1.f : 0.25f) : 0.f, DeltaSeconds, 4.f);
	BitAngle = FMath::Fmod(BitAngle + Turning * 1500.f * DeltaSeconds, 360.f);
	// It strikes as it turns: back slowly, forward at once
	Stroke = FMath::FInterpTo(Stroke, !bMotor ? 0.f : (bWild || bRage ? 4.f : (bGas ? 3.4f : 0.5f)), DeltaSeconds, 9.f);
	Blow = FMath::Fmod(Blow + DeltaSeconds * (bRage || bWild ? 11.f : 7.5f), 1.f);
	const float Back = Stroke * (Blow < 0.7f ? FMath::Sin(Blow / 0.7f * HALF_PI) : FMath::Cos((Blow - 0.7f) / 0.3f * HALF_PI));
	Bit->SetRelativeTransform(FTransform(FVector(0.0, 0.0, -BitHeight)) * FTransform(FRotator(0.f, 0.f, BitAngle).Quaternion(), FVector(-Back, 0.0, BitHeight)));
	CordOut = FMath::Max(0.f, CordOut - DeltaSeconds / 0.38f);
	const float Out = FMath::Sin(CordOut * PI);
	Cord->SetRelativeLocation(FMath::Lerp(CordMouth, CordPulled, Out));

	Pending *= FMath::Exp(-DeltaSeconds * 7.f);
	ShownSlip = FMath::FInterpTo(ShownSlip, FMath::Clamp(Slip / SlipSteps + Pending, -1.4f, 1.4f), DeltaSeconds, 16.f);
	if (Mode == ERYDrillMode::Idle)
	{
		if (bMoved)
		{
			bMoved = false;
			ShownSlip = ShownDeep = 0.f;
			Visual->SetRelativeTransform(VisualRest);
		}
		return;
	}
	bMoved = true;
	const float Time = static_cast<float>(FMath::Fmod(Now, 1000.0));
	const float Shakes = !bMotor ? 0.f : (bWild ? 1.4f : (bRage ? (bGas ? 2.2f : 1.5f) : (bWarn ? 1.0f : (bGas ? 0.45f : 0.16f))));
	const FVector Shake = URYTactileFX::Tremor(Time, Shakes, 3.f);
	const FTransform Here = MachineAt();
	if (bWild)
	{
		const FRotator Bucks(static_cast<float>(9.0 * FMath::Sin(Time * 15.0)), static_cast<float>(5.0 * FMath::Sin(Time * 11.0)), static_cast<float>(8.0 * FMath::Sin(Time * 9.0)));
		Visual->SetWorldTransform(FTransform(Bucks.Quaternion(), Shake) * Here);
	}
	else
	{
		// Deeper with the crack; torn aside it climbs out of the hole and skids over the skin of the stone
		const double Deep = IsValid(Stone) ? DeepIn(Stone) : 0.0;
		const double Holds = 1.0 - FMath::SmoothStep(0.55, 1.05, static_cast<double>(FMath::Abs(ShownSlip)));
		ShownDeep = FMath::FInterpTo(ShownDeep, static_cast<float>(FMath::Lerp(FMath::Min(Deep, DeepAtFirst), Deep, Holds)), DeltaSeconds, 7.f);
		// It swings round the bar in their hands: the tip leaves the crack. The hole itself keeps the bit straight
		const FRotator Aside(static_cast<float>(Shake.Z * 0.35), ShownSlip * 9.f * SwingLeft() + static_cast<float>(Shake.Y * 0.4), ShownSlip * 13.f);
		// The blows push it back into their arms
		const FVector Recoil(ShownDeep - Deep - 0.22 * (Stroke - Back), 0.0, 0.0);
		Visual->SetWorldTransform(FTransform(-Bar) * FTransform(Aside.Quaternion(), Bar + Shake * 0.5 + Recoil) * Here);
	}
	if (!bMotor)
	{
		return;
	}
	const FTransform Seen = Visual->GetComponentTransform();
	// ---- smoke: a thin thread while it works, thick clouds when it is angry
	if (Now >= NextSmoke)
	{
		const bool bAngry = bRage || bWarn || bWild;
		NextSmoke = Now + (bRage || bWild ? 0.07 : (bWarn ? 0.10 : (bGas ? 0.22 : 0.45)));
		const float Grey = bAngry ? 0.62f : 0.4f; // in the dark of the mine black smoke would not be seen
		Puff(this, Seen.TransformPosition(Exhaust), Seen.TransformVectorNoScale(FVector(0.0, 0.5, 1.0)).GetSafeNormal(), Grey, bAngry ? 1.25f : 0.6f, bAngry ? 0.7f : 0.25f);
		if (bRage || bWild)
		{
			URYTactileFX::Burst(this, Seen.TransformPosition(Exhaust), FVector::UpVector, FewSparks(2, FMath::FRand() < 0.25f));
		}
	}
	if (Mode == ERYDrillMode::Set && IsValid(Stone) && bGas)
	{
		const float Bite = 1.f - FMath::Clamp((FMath::Abs(ShownSlip) - Rules.GoodSlip) / FMath::Max(0.05f, 1.f - Rules.GoodSlip), 0.f, 1.f);
		Stone->SetHeat(bRage ? 0.1f : Bite);
		if (Now >= NextChips)
		{
			NextChips = Now + 0.09;
			const FVector Tip = Stone->GetHole() + Stone->GetActorRightVector() * (-22.0 * ShownSlip * SwingLeft()); // his right is the stone's left
			if (Bite > 0.1f && !bRage)
			{
				FRYBurstParams Bits = FRYBurstParams::Chips(StoneDust, 2);
				Bits.SizeCm = 2.f;
				Bits.Speed = 230.f;
				URYTactileFX::Burst(this, Tip, Stone->GetActorForwardVector(), Bits);
			}
			else
			{
				URYTactileFX::Burst(this, Tip, Stone->GetActorForwardVector(), FewSparks(3, FMath::FRand() < 0.3f)); // it skids over the hard skin
			}
		}
	}
}

void ARockDrill::ShowSound(float DeltaSeconds)
{
	const bool bRage = Phase == static_cast<uint8>(ERYDrillPhase::Rage), bWarn = Phase == static_cast<uint8>(ERYDrillPhase::Warn);
	const bool bWild = Mode == ERYDrillMode::Wild;
	if (bWasMotor && !bMotor)
	{
		URYTactileFX::Sound(this, StopSound, ERYProcSfx::None, Visual->GetComponentLocation(), 0.6f, 0.72f);
	}
	bWasMotor = bMotor;
	// Deep while it works; thin and high is the warning
	const float Wanted = !bMotor ? 0.f : (bWild ? 1.05f : (bRage ? (bGas ? 1.35f : 1.1f) : (bWarn ? 1.f : (bGas ? 0.55f : 0.3f))));
	Rev = FMath::FInterpTo(Rev, Wanted, DeltaSeconds, bMotor ? 5.f : 9.f);
	const float Time = static_cast<float>(FMath::Fmod(GetWorld()->GetTimeSeconds(), 1000.0));
	const float Wobble = bRage || bWild ? 0.07f * FMath::Sin(Time * 27.f) : 0.f;
	if (bMotor && !Motor->IsPlaying())
	{
		Motor->Play();
	}
	else if (!bMotor && Rev < 0.05f && Motor->IsPlaying())
	{
		Motor->Stop();
	}
	if (Motor->IsPlaying())
	{
		Motor->SetPitchMultiplier(0.42f + 0.62f * Rev + Wobble);
		Motor->SetVolumeMultiplier(FMath::Clamp(0.2f + 0.55f * Rev, 0.f, 0.8f));
	}
	const bool bGrinds = Mode == ERYDrillMode::Set && bMotor && bGas && !bRage && FMath::Abs(ShownSlip) < 0.95f;
	if (bGrinds != Grind->IsPlaying())
	{
		bGrinds ? Grind->FadeIn(0.12f, 1.f) : Grind->FadeOut(0.12f, 0.f);
	}
	if (bGrinds)
	{
		Grind->SetPitchMultiplier(0.55f - 0.12f * FMath::Abs(ShownSlip));
		Grind->SetVolumeMultiplier(0.45f);
	}
}

void ARockDrill::ShowHands()
{
	if (Mode != ERYDrillMode::Set)
	{
		return;
	}
	const FTransform Seen = Visual->GetComponentTransform();
	const bool bTwo = NumCrew() > 1;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		ACH_Prisoner* Who = Side == 0 ? CrewLeft.Get() : CrewRight.Get();
		if (!IsValid(Who))
		{
			continue;
		}
		const double Own = Side == 0 ? -1.0 : 1.0;
		if (Who->GetCarryComponent()->IsShownOnBody())
		{
			Who->GetCarryComponent()->HoldInBodyHandsAt(bTwo ? FVector(4.0, 9.0, 4.0) : FVector(4.0, 29.0, 4.0), Seen.TransformPosition(Bar + FVector(0.0, bTwo ? Own * GripSide : 0.0, 0.0)));
		}
		URYFirstPersonHands* Hands = Who->IsLocallyControlled() && !Who->IsThirdPerson() ? Who->GetFirstPersonHands() : nullptr;
		TInlineComponentArray<UCameraComponent*> Cameras(Who);
		UCameraComponent* const* Eyes = Cameras.FindByPredicate([](const UCameraComponent* C) { return C->GetFName() == TEXT("FirstPersonCamera"); });
		if (!Hands || !Eyes)
		{
			continue;
		}
		const FTransform View = (*Eyes)->GetComponentTransform();
		for (int32 Hand = 0; Hand < 2; ++Hand)
		{
			const double HandSide = Hand == FRYHandRig::Left ? -1.0 : 1.0;
			if (bTwo && HandSide != Own)
			{
				continue; // the other handle is his friend's
			}
			// The thumbs look at each other, the palms lie on the bar
			FVector At = Bar + FVector(0.0, HandSide * GripSide, 0.0), Thumb(0.0, -HandSide, 0.0);
			if (!bMotor && CordOut > 0.f && HandSide == (bTwo ? Own : -1.0))
			{
				At = Cord->GetRelativeLocation();
				Thumb = FVector(0.0, 1.0, 0.0);
			}
			const FVector Palm = View.InverseTransformVectorNoScale(Seen.TransformVectorNoScale(FVector(0.55, 0.0, -0.84)));
			Hands->HoldSmall(Hand, ERYHandPose::Grip, FTransform(FRotationMatrix::MakeFromZX(View.InverseTransformVectorNoScale(Seen.TransformVectorNoScale(Thumb)), Palm).ToQuat(),
				View.InverseTransformPositionNoScale(Seen.TransformPosition(At))), true);
		}
	}
}

FText ARockDrill::GetInteractPrompt_Implementation() const
{
	if (Mode == ERYDrillMode::Idle)
	{
		return Super::GetInteractPrompt_Implementation();
	}
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (Mode == ERYDrillMode::Wild)
	{
		return RYUseKeys::Line(ERYUse::Take, TEXT("YAKALA"));
	}
	return Mode == ERYDrillMode::Set && NumCrew() < 2 && Me && OddLocal::HandsFree(Me) ? RYUseKeys::Line(ERYUse::Take, TEXT("DİĞER KOLDAN TUT")) : FText::GetEmpty();
}

const TCHAR* ARockDrill::UseWords(const ACH_Prisoner* Prisoner) const { return AHardStone::InReach(Prisoner) ? TEXT("   [SOL TIK] TAŞA DAYA") : TEXT(""); }

// =====================================================================================================================
// The one who works it (his own machine)
// =====================================================================================================================

void ARockDrill::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	Pending = Unsent = 0.f;
	LocalSince = GetWorld()->GetTimeSeconds();
	CrossView = SideOf(Prisoner) == 1 ? 1.f : -1.f;
}

bool ARockDrill::TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move)
{
	if (Mode == ERYDrillMode::Set && bMotor)
	{
		const float Push = static_cast<float>(Move.X) * LookDegrees / FMath::Max(1.f, FRYDrillRules::Get().MouseDegrees);
		Unsent = FMath::Clamp(Unsent + Push, -0.6f, 0.6f);
		if (!HasAuthority())
		{
			Pending = FMath::Clamp(Pending + Push, -0.5f, 0.5f); // seen at once; what the server makes of it follows
		}
	}
	return true; // the view stands still, his arms move
}

void ARockDrill::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	const int32 Side = SideOf(Prisoner);
	if (!Tactile || Mode != ERYDrillMode::Set || !IsValid(Stone) || Side == INDEX_NONE)
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now >= NextSend && FMath::Abs(Unsent) > 0.004f)
	{
		NextSend = Now + 0.07;
		Tactile->LocalSendChoice(this, FMath::RoundToInt(Unsent * 1000.f));
		Unsent = 0.f;
	}
	FTransform Here = MachineAt();
	Here.AddToTranslation(Stone->GetActorForwardVector() * ((NumCrew() > 1 ? 0.0 : 1.0 - EyesFollow) * (DeepIn(Stone) - DeepAtFirst)));
	if (APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()))
	{
		PC->SetControlRotation(FRotator(-24.f, Here.Rotator().Yaw, 0.f)); // his arms hang on it
	}
	CrossView = FMath::FInterpTo(CrossView, Side == 0 ? -1.f : 1.f, DeltaSeconds, 4.f);
	const bool bRage = Phase == static_cast<uint8>(ERYDrillPhase::Rage);
	const float Time = static_cast<float>(FMath::Fmod(Now, 1000.0));
	const float Shakes = !bMotor ? 0.f : (bRage ? (bGas ? 1.7f : 0.9f) : (bGas ? 0.32f : 0.08f));
	// High and beside it, so that the bit is seen going into the stone before the motor
	const FVector From = Here.TransformPosition(FVector(-106.0, 56.0 * CrossView, 130.0) + URYTactileFX::Tremor(Time, Shakes, 11.f));
	const FVector To = Here.TransformPosition(FVector(28.0, 3.0 * CrossView, 26.0));
	FRotator Way = (To - From).Rotation();
	Way.Roll = ShownSlip * 2.5f;
	Tactile->LocalHoldCloseUp(From, Way, 92.f);
}

bool ARockDrill::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	Out.bSigns = true;
	if (Mode != ERYDrillMode::Set)
	{
		return true;
	}
	if (!bMotor)
	{
		Out.MouseSign = ERYMouseSign::Left;
		Out.SignWord = INVTEXT("İPİ ÇEK");
		return true;
	}
	// The machine itself tells everything; the signs only help him through the first fight
	const double Since = GetWorld()->GetTimeSeconds() - LocalSince;
	const bool bAngry = Phase != static_cast<uint8>(ERYDrillPhase::Calm);
	if (bAngry && bGas)
	{
		Out.MouseSign = ERYMouseSign::Left;
		Out.SignWord = INVTEXT("BIRAK");
		Out.SignTone = ERYTactileHudTone::Bad;
		Out.bSignNow = true;
	}
	else if (FMath::Abs(ShownSlip) > 0.45f)
	{
		Out.MouseSign = ERYMouseSign::Move;
		Out.HintArrow = FVector2D(ShownSlip > 0.f ? -1.0 : 1.0, 0.0);
		Out.SignTone = FMath::Abs(ShownSlip) > 0.9f ? ERYTactileHudTone::Bad : ERYTactileHudTone::Neutral;
	}
	else if (!bAngry && !bGas && Since < 40.0)
	{
		Out.MouseSign = ERYMouseSign::Left;
		Out.SignWord = INVTEXT("BASILI TUT");
	}
	return true;
}

// =====================================================================================================================
// Server: against the stone
// =====================================================================================================================

void ARockDrill::UseOwn(ACH_Prisoner* Prisoner)
{
	// Who, how often: ACaveOddity::HandleUse (he carries it, the row's cooldown). How far: InReach, measured here
	if (AHardStone* To = AHardStone::InReach(Prisoner))
	{
		SetAgainst(Prisoner, To);
	}
	else
	{
		OddLocal::Tell(Prisoner, TEXT("Parlayan çatlağı olan bir taşa yaklaş."));
	}
}

FVector ARockDrill::StandAt(int32 Side) const
{
	const double Beside = NumCrew() > 1 ? (Side == 0 ? -StandSide : StandSide) : 0.0;
	return MachineAt().TransformPosition(Bar + FVector(-StandBack, Beside, 0.0));
}

bool ARockDrill::SetAgainst(ACH_Prisoner* Who, AHardStone* To)
{
	if (!IsValid(To) || To->IsSplit() || Mode != ERYDrillMode::Idle)
	{
		return false;
	}
	ACH_Prisoner* Mate = Helper;
	Release();
	Body->SetSimulatePhysics(false);
	Place = EPlace::Resting;
	Mode = ERYDrillMode::Set;
	Stone = To;
	Pulls = 0;
	Slip = 0;
	Phase = 0;
	bGas = false;
	StopMotor();
	SetActorTransform(FTransform(-Underside()) * MachineAt(), false, nullptr, ETeleportType::TeleportPhysics);
	SetNetUpdateFrequency(30.f);
	OnRep_Mode();
	ForceNetUpdate();
	if (!TakeHandle(Who, 0))
	{
		LayDown();
		return false;
	}
	if (IsValid(Mate) && OddLocal::HandsFree(Mate) && FVector::Dist2D(Mate->GetActorLocation(), GetActorLocation()) < 400.0)
	{
		TakeHandle(Mate, 1);
	}
	return true;
}

bool ARockDrill::TakeHandle(ACH_Prisoner* Who, int32 Side)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	if (!Tactile)
	{
		return false;
	}
	(Side == 0 ? CrewLeft : CrewRight) = Who;
	StoodAt = DeepIn(Stone);
	bHolds[Side] = false;
	Pushed[Side] = 0.f;
	PushLeft[Side] = 0.5f;
	for (int32 i = 0; i < 2; ++i) // the first one steps aside for the second
	{
		if (ACH_Prisoner* One = i == 0 ? CrewLeft.Get() : CrewRight.Get(); IsValid(One))
		{
			FVector At = StandAt(i);
			At.Z = Stone->GetActorLocation().Z + One->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 6.0;
			One->TeleportTo(At, FRotator(0.f, MachineAt().Rotator().Yaw, 0.f), false, true);
		}
	}
	if (!Tactile->ServerBeginSession(this))
	{
		(Side == 0 ? CrewLeft : CrewRight) = nullptr;
		return false;
	}
	ForceNetUpdate();
	return true;
}

void ARockDrill::FollowIn()
{
	const double Step = DeepIn(Stone) - StoodAt;
	if (Step < 5.0)
	{
		return;
	}
	StoodAt += Step;
	SetActorTransform(FTransform(-Underside()) * MachineAt(), false, nullptr, ETeleportType::TeleportPhysics); // its body is in their way otherwise
	for (ACH_Prisoner* One : { CrewLeft.Get(), CrewRight.Get() })
	{
		if (IsValid(One))
		{
			One->SetActorLocation(One->GetActorLocation() - Stone->GetActorForwardVector() * Step, false);
		}
	}
}

void ARockDrill::Interact_Implementation(AController* Interactor)
{
	if (Mode != ERYDrillMode::Set)
	{
		Super::Interact_Implementation(Interactor);
		return;
	}
	// Who: a prisoner with free hands, and one handle is free. How far: measured here. How often: once per third of a second
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Who || !OddLocal::HandsFree(Who) || HelpedBy(Who) || NumCrew() > 1 || Now < NextInteract || FVector::Dist2D(Who->GetActorLocation(), GetActorLocation()) > 300.0)
	{
		return;
	}
	NextInteract = Now + 0.35;
	TakeHandle(Who, IsValid(CrewLeft) ? 1 : 0);
}

void ARockDrill::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	const int32 Side = SideOf(PawnOf(PC));
	if (Side == INDEX_NONE || Mode != ERYDrillMode::Set)
	{
		return;
	}
	if (Action == ERYTactileAction::Release)
	{
		bHolds[Side] = false;
		return;
	}
	if (Action != ERYTactileAction::Press)
	{
		return;
	}
	if (bMotor)
	{
		bHolds[Side] = true;
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextPull)
	{
		return;
	}
	NextPull = Now + 0.42;
	++Pulls;
	if (Pulls >= FRYDrillRules::Get().PullsToStart)
	{
		bMotor = true;
		Fight.Begin(FRYDrillRules::Get(), IsValid(Stone) ? Stone->GetCrack() : 0.f, FMath::Rand());
	}
	ForceNetUpdate();
	OnRep_Pulls();
}

void ARockDrill::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	// He says how far he pushed; how much of it counts is decided here (MostPush per second)
	const int32 Side = SideOf(PawnOf(PC));
	if (Side == INDEX_NONE || !bMotor)
	{
		return;
	}
	const float Push = FMath::Clamp(FMath::Clamp(Choice, -600, 600) / 1000.f, -PushLeft[Side], PushLeft[Side]);
	PushLeft[Side] -= FMath::Abs(Push);
	Pushed[Side] += Push;
}

void ARockDrill::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	const ACH_Prisoner* Who = PawnOf(PC);
	int32 Side = SideOf(Who);
	if (Side == INDEX_NONE)
	{
		// He left the game: his pawn is no longer his
		Side = CrewLeft && !IsValid(CrewLeft) ? 0 : (CrewRight && !IsValid(CrewRight) ? 1 : INDEX_NONE);
	}
	if (Side == INDEX_NONE || Mode != ERYDrillMode::Set)
	{
		return;
	}
	(Side == 0 ? CrewLeft : CrewRight) = nullptr;
	bHolds[Side] = false;
	ForceNetUpdate();
	if (NumCrew() > 0)
	{
		return; // his friend still has it
	}
	if (bMotor && (Reason != ERYTactileEndReason::Cancelled || Fight.Phase == ERYDrillPhase::Rage))
	{
		GoWild(false); // nobody turns his back on it while it rages
	}
	else
	{
		LayDown();
	}
}

void ARockDrill::EndSessions(ERYTactileEndReason Reason)
{
	ACH_Prisoner* Crew[2] = { CrewLeft, CrewRight };
	CrewLeft = CrewRight = nullptr;
	bHolds[0] = bHolds[1] = false;
	for (ACH_Prisoner* Who : Crew)
	{
		URYTactileComponent* Tactile = IsValid(Who) ? URYTactileComponent::FindFor(Who) : nullptr;
		if (Tactile && Tactile->GetActiveStation() == this)
		{
			Tactile->ServerEndSession(Reason);
		}
	}
}

void ARockDrill::StopMotor()
{
	bMotor = bGas = false;
	Pulls = 0;
	ShownPulls = 0;
	Phase = 0;
	Slip = 0;
}

void ARockDrill::LayDown()
{
	const AHardStone* Before = Stone;
	Mode = ERYDrillMode::Idle;
	StopMotor();
	Stone = nullptr;
	if (IsValid(Before))
	{
		// Across, between the stone and their feet
		SetActorTransform(FTransform(FRotator(0.f, 90.f, 0.f), FVector(AHardStone::HoleOut + 66.0, 0.0, HalfSize().Z + 12.0)) * Before->GetActorTransform(), false, nullptr, ETeleportType::TeleportPhysics);
	}
	SafeSpot = GetActorLocation();
	OnRep_Mode();
	Loosen(FVector::ZeroVector);
}

bool ARockDrill::TickOwn(float DeltaSeconds, ACH_Prisoner* Holder)
{
	if (Mode == ERYDrillMode::Set)
	{
		TickFight(DeltaSeconds);
		return true;
	}
	if (Mode == ERYDrillMode::Wild)
	{
		if (!Holder)
		{
			TickWild(DeltaSeconds);
			return true;
		}
		Mode = ERYDrillMode::Idle; // somebody has it
		StopMotor();
		OnRep_Mode();
		ForceNetUpdate();
	}
	if (const AActor* Thing = Holder ? static_cast<const AActor*>(Holder) : this; ADailyCave::Get(GetWorld()) && ADailyCave::IsAboveMine(Thing) && !Bay.Equals(FTransform::Identity))
	{
		OddLocal::Tell(Holder, TEXT("Matkap madende kalır."));
		BackToBay();
		return true;
	}
	return false;
}

void ARockDrill::TickFight(float DeltaSeconds)
{
	if (!IsValid(Stone) || Stone->IsSplit())
	{
		Mode = ERYDrillMode::Idle;
		EndSessions(ERYTactileEndReason::Finished);
		LayDown();
		return;
	}
	if (NumCrew() == 0)
	{
		bMotor ? GoWild(false) : LayDown(); // whoever held it is gone from the game
		return;
	}
	if (!bMotor)
	{
		return;
	}
	const FRYDrillRules& Rules = FRYDrillRules::Get();
	bGas = bHolds[0] || bHolds[1];
	const ERYDrillEnd End = Fight.Step(Rules, FMath::Min(DeltaSeconds, 0.1f), bGas, Pushed[0], Pushed[1], NumCrew());
	for (int32 i = 0; i < 2; ++i)
	{
		Pushed[i] = 0.f;
		PushLeft[i] = FMath::Min(0.8f, PushLeft[i] + Rules.MostPush * DeltaSeconds);
	}
	Slip = static_cast<int8>(FMath::RoundToInt(Fight.Slip * SlipSteps));
	Phase = static_cast<uint8>(Fight.Phase);
	Stone->SetCrack(FMath::Min(Fight.Crack, 0.996f));
	FollowIn();
	if (End == ERYDrillEnd::Torn)
	{
		Stone->SetCrack(Fight.Crack * Rules.LossKeeps);
		GoWild(true);
	}
	else if (End == ERYDrillEnd::Split)
	{
		AHardStone* Done = Stone;
		ACH_Prisoner* Who = IsValid(CrewLeft) ? CrewLeft.Get() : CrewRight.Get();
		Done->Split();
		if (ADailyCave* Cave = ADailyCave::Get(GetWorld()))
		{
			Cave->DropHardStone(Done->GetActorTransform(), Who, Rules.StoneInside, Rules.FindsInside);
		}
		for (ACH_Prisoner* One : { CrewLeft.Get(), CrewRight.Get() })
		{
			if (IsValid(One))
			{
				OddLocal::Tell(One, TEXT("Taş ikiye ayrıldı!"), ENotifySeverity::Success);
			}
		}
		Mode = ERYDrillMode::Idle;
		EndSessions(ERYTactileEndReason::Finished);
		LayDown();
	}
}

// =====================================================================================================================
// Server: on its own
// =====================================================================================================================

void ARockDrill::GoWild(bool bThrowCrew)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const FRYDrillRules& Rules = FRYDrillRules::Get();
	ACH_Prisoner* Crew[2] = { CrewLeft, CrewRight };
	const FVector Back = IsValid(Stone) ? Stone->GetActorForwardVector() : -GetActorForwardVector();
	if (IsValid(Stone))
	{
		// It jumps out of the hole: from in there it would find no way
		SetActorLocation((FTransform(-Underside()) * MachineAt()).GetLocation() + Back * (DeepIn(Stone) - DeepAtFirst), false, nullptr, ETeleportType::TeleportPhysics);
	}
	Mode = ERYDrillMode::Wild;
	Stone = nullptr;
	Slip = 0;
	Phase = static_cast<uint8>(ERYDrillPhase::Rage);
	bGas = true;
	bMotor = true;
	EndSessions(ERYTactileEndReason::Interrupted);
	for (int32 i = 0; i < 2; ++i)
	{
		if (IsValid(Crew[i]))
		{
			OddLocal::Tell(Crew[i], TearText, ENotifySeverity::Warning);
			ShovedAt.Add(Crew[i], Now);
			if (bThrowCrew)
			{
				const FVector Aside = FVector::CrossProduct(FVector::UpVector, Back) * (i == 0 ? 1.0 : -1.0);
				Crew[i]->LaunchCharacter((Back + Aside * 0.7).GetSafeNormal() * Rules.ShoveSide * 0.75 + FVector(0.0, 0.0, Rules.ShoveUp), true, true);
			}
		}
	}
	WildSince = Now;
	WildUntil = Now + Rules.RunSeconds;
	HopYaw = static_cast<float>(Back.Rotation().Yaw);
	OnRep_Mode();
	ForceNetUpdate();
	BeginHop();
}

void ARockDrill::BeginHop()
{
	const FRYDrillRules& Rules = FRYDrillRules::Get();
	const ADailyCave* Cave = ADailyCave::Get(GetWorld());
	const FDailyCaveLayout* Plan = Cave ? Cave->GetPlan() : nullptr;
	HopTime = 0.f;
	HopFrom = HopTo = GetActorLocation();
	const FVector From = HopFrom;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(DrillHop), false, this);
	auto FloorAt = [&](const FVector& At, FVector& Out)
	{
		FHitResult Floor;
		if (GetWorld()->LineTraceSingleByObjectType(Floor, At + FVector(0.0, 0.0, 70.0), At - FVector(0.0, 0.0, 190.0), FCollisionObjectQueryParams(ECC_WorldStatic), Params) && Floor.ImpactNormal.Z > 0.6)
		{
			Out = Floor.ImpactPoint + FVector(0.0, 0.0, HalfSize().Z);
			return true;
		}
		return false;
	};
	auto MayBe = [&](const FVector& At)
	{
		if (!Plan)
		{
			return true;
		}
		const FVector2D On(Cave->GetActorTransform().InverseTransformPosition(At));
		return Cave->IsOpenGround(On, 36.f) && !Plan->NearTrack(On, Rules.KeepOffTrack);
	};
	const ACH_Prisoner* Nearest = nullptr;
	double Near = 500.0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (const double Far = FVector::Dist(It->GetActorLocation(), From); Far < Near)
		{
			Near = Far;
			Nearest = *It;
		}
	}
	const FVector Away = Nearest ? (From - Nearest->GetActorLocation()).GetSafeNormal2D() : FVector::ZeroVector;
	double Best = -100.0;
	for (int32 i = 0; i < 24; ++i)
	{
		const double Far = Rules.RunSpeed * Rules.HopSeconds * (i < 16 ? 1.0 : 0.5);
		const float Yaw = HopYaw + (i < 16 ? 22.5f * i : 45.f * i);
		const FVector Way = FRotator(0.f, Yaw, 0.f).Vector();
		const double Score = FMath::Cos(FMath::DegreesToRadians(Yaw - HopYaw)) * 0.7 + (Way | Away) * 0.45 + FMath::FRandRange(0.0, 0.5) - (i < 16 ? 0.0 : 0.8);
		const FVector To = From + Way * Far;
		FVector On;
		FHitResult Wall;
		if (Score <= Best || !MayBe(To) || !MayBe(From + Way * (Far * 0.5)) || !FloorAt(To, On)
			|| GetWorld()->SweepSingleByObjectType(Wall, From + FVector(0.0, 0.0, 34.0), On + FVector(0.0, 0.0, 34.0), FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(26.f), Params))
		{
			continue;
		}
		Best = Score;
		HopTo = On;
	}
	if (Best > -50.0)
	{
		HopYaw = static_cast<float>((HopTo - From).Rotation().Yaw);
	}
	else
	{
		FloorAt(From, HopTo); // nowhere to go: it dances on the spot
		HopYaw = FMath::FRandRange(-180.f, 180.f);
	}
}

void ARockDrill::TickWild(float DeltaSeconds)
{
	const FRYDrillRules& Rules = FRYDrillRules::Get();
	const double Now = GetWorld()->GetTimeSeconds();
	HopTime += FMath::Min(DeltaSeconds, 0.1f) / FMath::Max(0.1f, Rules.HopSeconds);
	const float Part = FMath::Min(1.f, HopTime);
	const FVector At = FMath::Lerp(HopFrom, HopTo, static_cast<double>(Part)) + FVector(0.0, 0.0, 4.0 * Rules.HopHeight * Part * (1.f - Part));
	const float Yaw = FMath::FixedTurn(static_cast<float>(GetActorRotation().Yaw), HopYaw, 540.f * DeltaSeconds);
	SetActorLocationAndRotation(At, FRotator(0.f, Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	ShoveAway();
	if (HopTime < 1.f)
	{
		return;
	}
	SafeSpot = HopTo;
	Multicast_Fx(ECaveOddityFx::Thud, HopTo, 0.6f);
	if (Now >= WildUntil)
	{
		Mode = ERYDrillMode::Idle; // it has run dry
		StopMotor();
		OnRep_Mode();
		Loosen(FVector::ZeroVector);
		return;
	}
	BeginHop();
}

void ARockDrill::ShoveAway()
{
	const FRYDrillRules& Rules = FRYDrillRules::Get();
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector At = GetActorLocation();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const FVector To = It->GetActorLocation() - At;
		const double* Last = ShovedAt.Find(*It);
		if (To.Size2D() > 88.0 || FMath::Abs(To.Z) > 140.0 || (Last && Now - *Last < 1.3) || It->IsAdminSpectating() || It->IsTased())
		{
			continue;
		}
		ShovedAt.Add(*It, Now);
		It->LaunchCharacter((To.GetSafeNormal2D() + FRotator(0.f, HopYaw, 0.f).Vector() * 0.6).GetSafeNormal() * Rules.ShoveSide + FVector(0.0, 0.0, Rules.ShoveUp), true, true);
		Multicast_Fx(ECaveOddityFx::Thud, It->GetActorLocation(), 1.f);
	}
}

ARockDrill* ARockDrill::Find(const UWorld* World)
{
	for (const TWeakObjectPtr<ACaveOddity>& Weak : OddLocal::All)
	{
		if (ARockDrill* Drill = Cast<ARockDrill>(Weak.Get()); Drill && Drill->GetWorld() == World)
		{
			return Drill;
		}
	}
	return nullptr;
}

ARockDrill* ARockDrill::WildInReach(const ACH_Prisoner* Prisoner)
{
	ARockDrill* Drill = Prisoner && OddLocal::HandsFree(Prisoner) && !HelpedBy(Prisoner) ? Find(Prisoner->GetWorld()) : nullptr;
	if (!Drill || Drill->Mode != ERYDrillMode::Wild)
	{
		return nullptr;
	}
	const FVector To = Drill->GetActorLocation() - Prisoner->GetActorLocation();
	const FVector Ahead = FRotator(0.f, (Prisoner->GetController() ? Prisoner->GetControlRotation() : Prisoner->GetBaseAimRotation()).Yaw, 0.f).Vector();
	return To.Size() < FRYDrillRules::Get().CatchReach && (To.Size2D() < 60.0 || FVector::DotProduct(To.GetSafeNormal2D(), Ahead) > 0.2) ? Drill : nullptr;
}

void ARockDrill::BackToBay()
{
	const bool bHeld = GetKeeper() != nullptr;
	Mode = ERYDrillMode::Idle;
	EndSessions(ERYTactileEndReason::Interrupted);
	StopMotor();
	Stone = nullptr;
	if (bHeld || GetAttachParentActor())
	{
		Release();
	}
	SetActorTransform(FTransform(FVector(0.0, 0.0, HalfSize().Z + 10.0)) * Bay, false, nullptr, ETeleportType::TeleportPhysics);
	SafeSpot = GetActorLocation();
	OnRep_Mode();
	Loosen(FVector::ZeroVector);
}

ARockDrill* ARockDrill::PutInBay(ADailyCave* Cave, const FTransform& Where)
{
	if (!Cave || !Cave->HasAuthority())
	{
		return nullptr;
	}
	ARockDrill* Drill = Find(Cave->GetWorld());
	if (!Drill)
	{
		Drill = Cast<ARockDrill>(Make(Cave->GetWorld(), TEXT("RockDrill"), 0, NoLuck, Where.GetLocation() + FVector(0.0, 0.0, 45.0), FVector::ZeroVector));
	}
	if (Drill)
	{
		Drill->Bay = Where;
		Drill->BackToBay();
	}
	return Drill;
}

// =====================================================================================================================
// Tests
// =====================================================================================================================

bool ARockDrill::Debug_Set()
{
#if UE_BUILD_SHIPPING
	return false;
#else
	ACH_Prisoner* Holder = GetHolder();
	AHardStone* To = Holder ? AHardStone::InReach(Holder) : nullptr;
	return To && SetAgainst(Holder, To);
#endif
}

void ARockDrill::Debug_TearLoose()
{
#if !UE_BUILD_SHIPPING
	if (HasAuthority() && Mode == ERYDrillMode::Set)
	{
		Stone->SetCrack(Stone->GetCrack() * FRYDrillRules::Get().LossKeeps);
		GoWild(true);
	}
#endif
}

float ARockDrill::Debug_TrackDistance() const
{
	const ADailyCave* Cave = ADailyCave::Get(GetWorld());
	if (!Cave || !Cave->GetPlan())
	{
		return -1.f;
	}
	const FVector2D On(Cave->GetActorTransform().InverseTransformPosition(GetActorLocation()));
	return static_cast<float>(FVector2D::Distance(On, FVector2D(Cave->GetPlan()->NearestOnTrack(On))));
}

void ARockDrill::Debug_Look(ACH_Prisoner* Who, float Right)
{
#if !UE_BUILD_SHIPPING
	TactileLocalLook(Who, FVector2D(Right, 0.0));
#endif
}
