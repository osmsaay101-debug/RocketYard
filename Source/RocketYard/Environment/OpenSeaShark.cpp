#include "Environment/OpenSeaShark.h"

#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/IslandSafety.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/SeaCatch.h"

DEFINE_LOG_CATEGORY_STATIC(LogOpenSeaShark, Log, All);

namespace OpenSeaLocal
{
	/** SM_Shark's own space (cm, head +X): the middle between its teeth, and the top of its fin */
	const FVector Mouth(95.0, 0.0, -10.0);
	const FVector Fin(-5.0, 0.0, 60.0);
	/** One who lies in a seat (ERYSeatPose::Bed): the middle of his body as seen from the seat */
	const FVector Lying(15.0, 0.0, 90.0);
	/** It comes up from this deep */
	constexpr float DeepDown = 500.f;
	constexpr int32 MostFoam = 14;
	constexpr float FoamLife = 2.6f;

	FVector2D Heading(double Yaw)
	{
		return FVector2D(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)));
	}

	float YawOf(const FVector2D& Way) { return static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X))); }

	float Part(double T, double Whole) { return Whole > 0.0 ? static_cast<float>(FMath::Clamp(T / Whole, 0.0, 1.0)) : 1.f; }

	/** The part of the way to its goal that something quick to follow (per second) makes in Dt */
	float Ease(float Quick, float Dt) { return 1.f - FMath::Exp(-Quick * Dt); }
}

const FOpenSeaSharkRow& FOpenSeaSharkRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	static bool bTried = false;
	if (!Kept.IsValid() && !bTried)
	{
		UDataTable* Loaded = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_OpenSeaShark.DT_OpenSeaShark"));
		bTried = Loaded == nullptr; // asked for every frame: a missing table is not looked for again
		if (Loaded)
		{
			Loaded->AddToRoot();
		}
		Kept = Loaded;
	}
	const UDataTable* Table = Kept.Get();
	const FOpenSeaSharkRow* Found = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FOpenSeaSharkRow>(TEXT("Default"), TEXT("OpenSeaShark"), false) : nullptr;
	static const FOpenSeaSharkRow Built;
	return Found ? *Found : Built;
}

// ---------------------------------------------------------------------------------------------------------------------
// The rules

float FOpenSeaRules::Closing(const FOpenSeaSharkRow& R, float Shore) const
{
	const float Way = (Shore - R.WarnDistance) / FMath::Max(1.f, R.BiteDistance - R.WarnDistance);
	return FMath::Clamp(FMath::Max(Way, Waited / FMath::Max(1.f, R.Patience)), 0.f, 1.f);
}

bool FOpenSeaRules::Step(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look, float Dt)
{
	Age += Dt;
	const EOpenSeaSharkPhase Was = Phase;
	switch (Phase)
	{
	case EOpenSeaSharkPhase::Circling:
	{
		if (Look.DryFor > R.DrySeconds || Look.Shore < R.CalmDistance)
		{
			Phase = EOpenSeaSharkPhase::Leaving;
			break;
		}
		if (Age < R.RiseSeconds)
		{
			break;
		}
		const bool bHome = GoesHome(R, Look);
		Waited += bHome ? 0.f : Dt;
		// Near it counts only when he has had the time to turn round: its first circle may lead it past him
		const bool bAtIt = Look.Apart < R.TooNear && !bHome && Age >= 2.f * R.RiseSeconds;
		if (Look.Shore > R.BiteDistance || Waited > R.Patience || bAtIt)
		{
			Phase = EOpenSeaSharkPhase::Charging;
		}
		break;
	}
	case EOpenSeaSharkPhase::Charging:
		// G-183: once past BiteDistance the shark always eats him; brief dry jitter never cancels a committed attack
		if (Look.Shore <= R.BiteDistance && (Look.DryFor > R.DrySeconds || Look.Shore < R.CalmDistance * 0.85f))
		{
			Phase = EOpenSeaSharkPhase::Leaving; // never near the shore
		}
		else if (Age > R.ChargeSecondsMost || (Age > R.RunUpSeconds && Look.ToMouth < R.BiteReach))
		{
			Phase = EOpenSeaSharkPhase::Biting;
		}
		break;
	case EOpenSeaSharkPhase::Biting:
		if (Age > R.BiteSeconds)
		{
			Phase = EOpenSeaSharkPhase::Leaving;
		}
		break;
	default:
		break;
	}
	if (Phase == Was)
	{
		return false;
	}
	Age = 0.f;
	return true;
}

FVector2D FOpenSeaCourse::Mouth(const FOpenSeaSharkRow& R) const
{
	return At + OpenSeaLocal::Heading(Yaw) * (OpenSeaLocal::Mouth.X * R.Size);
}

void FOpenSeaCourse::Begin(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look, float InRound)
{
	Round = InRound < 0.f ? -1.f : 1.f;
	Hub = Look.At;
	At = Look.At + Look.Out * (R.CircleWide * 1.25);
	Yaw = static_cast<float>(FRotator::NormalizeAxis(OpenSeaLocal::YawOf(Look.Out) + Round * 90.f));
	Speed = R.CircleSlow;
}

void FOpenSeaCourse::Swim(float ToYaw, float Ahead, float Most, float ToSpeed, float SpeedUp, float Dt)
{
	const float Wanted = FMath::Clamp(Ahead + FMath::FindDeltaAngleDegrees(Yaw, ToYaw) * 3.f, -Most, Most);
	YawRate += (Wanted - YawRate) * OpenSeaLocal::Ease(7.f, Dt);
	Yaw = static_cast<float>(FRotator::NormalizeAxis(Yaw + YawRate * Dt));
	Speed = FMath::FInterpConstantTo(Speed, ToSpeed, Dt, SpeedUp);
	At += OpenSeaLocal::Heading(Yaw) * (Speed * Dt);
}

void FOpenSeaCourse::Circle(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look, float Closing, float Dt)
{
	const bool bHome = FOpenSeaRules::GoesHome(R, Look);
	const FVector2D Behind = Look.At - Hub;
	const double Far = Behind.Size();
	const double Follows = FMath::Max((bHome ? 600.0 : R.FollowSpeed) * Dt, Far - (bHome ? 60.0 : R.FollowSlack));
	Hub += Behind.GetSafeNormal() * FMath::Min3(Far, Follows, 700.0 * Dt);

	// Along the circle, and the more inwards the farther it is outside of it
	const double Radius = FMath::Lerp(R.CircleWide, R.CircleTight, Closing);
	const float ToSpeed = FMath::Lerp(R.CircleSlow, R.CircleFast, Closing);
	const FVector2D Off = At - Hub;
	const double Apart = FMath::Max(200.0, Off.Size());
	const float In = static_cast<float>(FMath::Clamp((Apart / Radius - 1.0) * 110.0, -50.0, 65.0));
	Swim(OpenSeaLocal::YawOf(Off) + Round * (90.f + In), Round * static_cast<float>(FMath::RadiansToDegrees(Speed / Apart)), 130.f, ToSpeed, 300.f, Dt);
}

void FOpenSeaCourse::Charge(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look, float Age, float Dt)
{
	const FVector2D To = Look.At - At;
	const double Far = To.Size();
	bComes = bComes || Age >= R.RunUpSeconds || Far > 1400.0;
	if (!bComes)
	{
		Swim(OpenSeaLocal::YawOf(-To), 0.f, 150.f, R.CircleFast, 500.f, Dt);
		return;
	}
	// To where he will be. The later, the sharper it turns: nobody swims round it for long
	const float ToYaw = OpenSeaLocal::YawOf(To + Look.Way * FMath::Min(1.0, Far / FMath::Max(1.f, R.ChargeSpeed)));
	const bool bBefore = FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw, ToYaw)) < 50.f;
	Swim(ToYaw, 0.f, FMath::Lerp(210.f, 500.f, OpenSeaLocal::Part(Age, R.ChargeSecondsMost)), bBefore ? R.ChargeSpeed : R.CircleFast, 900.f, Dt);
}

void FOpenSeaCourse::Go(const FOpenSeaSharkRow& R, const FOpenSeaRules& Rules, const FOpenSeaLook& Look, float Dt)
{
	switch (Rules.Phase)
	{
	case EOpenSeaSharkPhase::Circling:
		Circle(R, Look, Rules.Closing(R, Look.Shore), Dt);
		break;
	case EOpenSeaSharkPhase::Charging:
		Charge(R, Look, Rules.Age, Dt);
		break;
	case EOpenSeaSharkPhase::Biting:
		Swim(Yaw, 0.f, 60.f, 300.f, 1500.f, Dt); // its way carries it on while it goes down
		break;
	default:
		Swim(OpenSeaLocal::YawOf(Look.Out), 0.f, 90.f, 520.f, 250.f, Dt);
		break;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The shark

AOpenSeaShark::AOpenSeaShark()
{
	bReplicates = true;
	SetReplicateMovement(false); // every machine moves it by Word and the server's clock
	SetNetUpdateFrequency(20.f);
	SetNetCullDistanceSquared(FMath::Square(25000.f));
	PrimaryActorTick.bCanEverTick = true;

	Base = CreateDefaultSubobject<USceneComponent>(TEXT("Base"));
	SetRootComponent(Base);
	Base->SetMobility(EComponentMobility::Movable);

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Base);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetGenerateOverlapEvents(false);
	Body->SetCanEverAffectNavigation(false);
	Body->SetBoundsScale(1.6f); // the material bends the tail out of the mesh's own bounds

	Jaws = CreateDefaultSubobject<USceneComponent>(TEXT("Jaws"));
	Jaws->SetupAttachment(Base);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> PlaneFinder(TEXT("/Engine/BasicShapes/Plane.Plane"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> FoamFinder(TEXT("/Game/Art/Ships/Shared/M_BoatFoam.M_BoatFoam"));
	FoamMesh = PlaneFinder.Object;
	FoamMaterial = FoamFinder.Object;
}

void AOpenSeaShark::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AOpenSeaShark, State);
	DOREPLIFETIME(AOpenSeaShark, Word);
}

double AOpenSeaShark::ServerNow() const
{
	const AGameStateBase* GS = GetWorld()->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

AOpenSeaShark* AOpenSeaShark::ComeUp(ACH_Prisoner& Swimmer, double FromShore, const FVector2D& NearestShore)
{
	UWorld* World = Swimmer.GetWorld();
	const FOpenSeaSharkRow& R = FOpenSeaSharkRow::Get();
	if (!Swimmer.HasAuthority() || !FOpenSeaRules::ComesUp(R, static_cast<float>(FromShore)))
	{
		return nullptr;
	}
	for (TActorIterator<AOpenSeaShark> It(World); It; ++It)
	{
		if (It->State.Prey == &Swimmer)
		{
			return nullptr; // also while the last one swims away: that is his breather
		}
	}
	FOpenSeaLook Look;
	Look.At = FVector2D(Swimmer.GetActorLocation());
	Look.Out = (Look.At - NearestShore).GetSafeNormal();
	FOpenSeaCourse Begun;
	Begun.Begin(R, Look, FMath::RandBool() ? 1.f : -1.f);

	const float Surface = USeaWaterLibrary::GetSeaLevelZ(World);
	const FTransform Place(FRotator(0.f, Begun.Yaw, 0.f), FVector(Begun.At, Surface - OpenSeaLocal::DeepDown));
	AOpenSeaShark* Shark = World->SpawnActorDeferred<AOpenSeaShark>(StaticClass(), Place, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Shark)
	{
		return nullptr;
	}
	Shark->Course = Begun;
	Shark->Shore = static_cast<float>(FromShore);
	Shark->Out = Look.Out;
	Shark->Depth = OpenSeaLocal::DeepDown;
	Shark->State.Prey = &Swimmer;
	Shark->State.Since = Shark->ServerNow();
	Shark->FinishSpawning(Place);
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Swimmer.GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("KÖPEKBALIĞI! Hemen kıyıya dön!")), ENotifySeverity::Danger);
	}
	return Shark;
}

void AOpenSeaShark::BeginPlay()
{
	Super::BeginPlay();
	SurfaceZ = USeaWaterLibrary::GetSeaLevelZ(this);
	if (URYTactileFX::ShowsCosmetics(this))
	{
		Body->SetStaticMesh(FRYSeaCatch::Get(ESeaCatchType::Shark).Mesh);
		for (int32 i = 0; i < Body->GetNumMaterials(); ++i)
		{
			if (UMaterialInstanceDynamic* Skin = Body->GetMaterial(i) ? Body->CreateDynamicMaterialInstance(i) : nullptr)
			{
				Skins.Add(Skin);
			}
		}
	}
	ShowPhase();
}

void AOpenSeaShark::OnRep_State()
{
	ShowPhase();
}

void AOpenSeaShark::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = ServerNow();
	if (HasAuthority())
	{
		ServerTick(Now, DeltaSeconds);
		if (IsActorBeingDestroyed())
		{
			return;
		}
	}
	else
	{
		FollowTheWord(Now, DeltaSeconds);
	}
	PoseBody(Now, DeltaSeconds);
	if (URYTactileFX::ShowsCosmetics(this))
	{
		Draw(Now, DeltaSeconds);
		DrawForHim(Now, DeltaSeconds);
	}
}

FVector AOpenSeaShark::MouthAt() const
{
	return Body->GetComponentTransform().TransformPosition(OpenSeaLocal::Mouth);
}

// ---------------------------------------------------------------------------------------------------------------------
// Server

FOpenSeaLook AOpenSeaShark::LookAtHim(float Dt)
{
	FOpenSeaLook Look;
	Look.At = Course.At;
	Look.Out = Out;
	Look.DryFor = 1000.f;
	const ACH_Prisoner* Him = IsValid(State.Prey) ? State.Prey.Get() : nullptr;
	if (!Him || !Him->GetController())
	{
		return Look; // he has left the game
	}
	const FVector At = Him->GetActorLocation();
	const bool bSwims = Him->GetCharacterMovement()->IsSwimming() && !Him->IsSeated() && !Him->IsAdminFlying();
	DryFor = bSwims ? 0.f : DryFor + Dt;
	ShoreAge += Dt;
	if (ShoreAge >= 0.2f)
	{
		const float Was = Shore;
		FVector2D Nearest(At);
		const URYIslandSafety* Island = URYIslandSafety::Get(this);
		Shore = Island ? static_cast<float>(Island->ShoreDistance(At, Nearest)) : -1.f;
		Homeward = FMath::Lerp(Homeward, (Was - Shore) / ShoreAge, 0.5f);
		Out = Shore > 1.f ? (FVector2D(At) - Nearest).GetSafeNormal() : Out;
		ShoreAge = 0.f;
	}
	Look.At = FVector2D(At);
	Look.Way = FVector2D(Him->GetVelocity());
	Look.Out = Out;
	Look.Shore = Shore;
	Look.Homeward = Homeward;
	Look.Apart = static_cast<float>(FVector::Dist(At, GetActorLocation()));
	Look.ToMouth = static_cast<float>(FVector::Dist(At, MouthAt()));
	Look.DryFor = Look.Apart > 5000.f ? 1000.f : DryFor; // somebody took him away from here
	return Look;
}

void AOpenSeaShark::ServerTick(double Now, float Dt)
{
	const FOpenSeaSharkRow& R = FOpenSeaSharkRow::Get();
	const FOpenSeaLook Look = LookAtHim(Dt);
	if (Rules.Step(R, Look, Dt))
	{
		UE_LOG(LogOpenSeaShark, Log, TEXT("G-169: %s %s him after %.1f s: %.0f cm from the shore, %.0f from it, out of the water for %.1f s"), *GetNameSafe(State.Prey),
			Rules.Phase == EOpenSeaSharkPhase::Charging ? TEXT("- the shark comes for") : Rules.Phase == EOpenSeaSharkPhase::Biting ? TEXT("- it has") : TEXT("- it leaves"),
			Now - State.Since, Look.Shore, Look.Apart, FMath::Min(Look.DryFor, 999.f));
		SetPhase(Rules.Phase, Now);
	}
	else if (Rules.Phase == EOpenSeaSharkPhase::Leaving && Rules.Age > R.LeaveSeconds)
	{
		Destroy();
		return;
	}
	Course.Go(R, Rules, Look, Dt);

	float ToDepth = R.FinDepth;
	float Sinks = (OpenSeaLocal::DeepDown - R.FinDepth) / FMath::Max(0.1f, R.RiseSeconds);
	if (Rules.Phase == EOpenSeaSharkPhase::Charging)
	{
		// The fin goes under while it takes its run. Then with the mouth to where he is, its back out of the water
		const double Him = IsValid(State.Prey) ? State.Prey->GetActorLocation().Z : SurfaceZ;
		ToDepth = Course.bComes ? FMath::Clamp(static_cast<float>(SurfaceZ - Him + OpenSeaLocal::Mouth.Z * R.Size), 35.f, 420.f) : R.FinDepth + 90.f;
		Sinks = 320.f;
	}
	else if (Rules.Phase == EOpenSeaSharkPhase::Biting)
	{
		ToDepth = Rules.Age < R.SnapSeconds ? Depth : 5000.f;
		Sinks = R.DiveSpeed;
	}
	else if (Rules.Phase == EOpenSeaSharkPhase::Leaving)
	{
		ToDepth = 5000.f;
		Sinks = R.DiveSpeed;
	}
	const float WasDeep = Depth;
	Depth = FMath::FInterpConstantTo(Depth, ToDepth, Dt, Sinks);
	SetActorLocationAndRotation(FVector(Course.At, SurfaceZ - Depth), FRotator(0.f, Course.Yaw, 0.f));

	Word.At = GetActorLocation();
	Word.Yaw = Course.Yaw;
	Word.YawRate = Course.YawRate;
	Word.Speed = Course.Speed;
	Word.Climb = Dt > UE_SMALL_NUMBER ? (WasDeep - Depth) / Dt : 0.f;
	Word.Closing = static_cast<uint8>(FMath::RoundToInt32(Rules.Closing(R, Look.Shore) * 255.f));
	Word.Time = Now;
}

void AOpenSeaShark::SetPhase(EOpenSeaSharkPhase Phase, double Now)
{
	if (State.Phase == EOpenSeaSharkPhase::Biting)
	{
		LetGo();
	}
	State.Phase = Phase;
	State.Since = Now;
	if (Phase == EOpenSeaSharkPhase::Biting && IsValid(State.Prey))
	{
		Catch(*State.Prey);
	}
	ForceNetUpdate();
	ShowPhase();
}

void AOpenSeaShark::Catch(ACH_Prisoner& Prey)
{
	// At the end of its time it may still be a little off: the mouth goes to him
	const FOpenSeaSharkRow& R = FOpenSeaSharkRow::Get();
	const FVector2D Off = FVector2D(Prey.GetActorLocation()) - Course.Mouth(R);
	Course.At += Off.GetSafeNormal() * FMath::Max(0.0, Off.Size() - R.BiteReach);

	FVector Dry = Prey.GetActorLocation();
	const URYIslandSafety* Island = URYIslandSafety::Get(this);
	if (!Island || !Island->GetLastPlace(&Prey, Dry))
	{
		const AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
		Dry = GM ? GM->GetDormWakeLocation() - FVector(0.0, 0.0, Prey.GetSimpleCollisionHalfHeight()) : Dry;
	}
	Prey.GetToolsComponent()->DestroyActiveBobber();
	Prey.GetCarryComponent()->LoseAtSea(Dry);
	if (UCOMP_PrisonerStash* Stash = Prey.GetStashComponent())
	{
		Stash->ClearAllInventoryForShark(); // G-183: waking up in the dorm with empty pockets
	}
	if (!Prey.IsTased())
	{
		Prey.SitInSeat(Jaws, ERYSeatPose::Bed);
	}
}

void AOpenSeaShark::LetGo()
{
	// Unless somebody else has taken him out of its jaws
	if (ACH_Prisoner* Him = IsValid(State.Prey) ? State.Prey.Get() : nullptr; Him && (Him->GetSeat() == Jaws || Him->IsTased()))
	{
		Him->WakeUpInDorm();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine

void AOpenSeaShark::FollowTheWord(double Now, float Dt)
{
	if (Word.Time <= 0.0)
	{
		return;
	}
	const float Ahead = static_cast<float>(FMath::Clamp(Now - Word.Time, 0.0, 0.5));
	const float ToYaw = Word.Yaw + Word.YawRate * Ahead;
	const FVector To = FVector(Word.At) + FVector(OpenSeaLocal::Heading(Word.Yaw + Word.YawRate * Ahead * 0.5f) * (Word.Speed * Ahead), Word.Climb * Ahead);
	FVector At = GetActorLocation();
	float Yaw = static_cast<float>(GetActorRotation().Yaw);
	if (!bShown || FVector::DistSquared(At, To) > FMath::Square(1200.0))
	{
		bShown = true;
		At = To;
		Yaw = ToYaw;
	}
	else
	{
		// On at the same speed, and what is still wrong melts away
		const float A = OpenSeaLocal::Ease(8.f, Dt);
		Yaw += Word.YawRate * Dt;
		At += FVector(OpenSeaLocal::Heading(Yaw) * (Word.Speed * Dt), Word.Climb * Dt);
		At += (To - At) * A;
		Yaw += FMath::FindDeltaAngleDegrees(Yaw, ToYaw) * A;
	}
	SetActorLocationAndRotation(At, FRotator(0.f, Yaw, 0.f));
}

void AOpenSeaShark::PoseBody(double Now, float Dt)
{
	const FOpenSeaSharkRow& R = FOpenSeaSharkRow::Get();
	const float A = OpenSeaLocal::Ease(6.f, Dt);
	Lean += (FMath::Clamp(Word.YawRate * 0.2f, -28.f, 28.f) - Lean) * A;
	Nose += (FMath::Clamp(OpenSeaLocal::YawOf(FVector2D(FMath::Max(Word.Speed, 80.f), Word.Climb)), -48.f, 40.f) - Nose) * A;
	FRotator Turn(Nose, 0.f, Lean);
	if (const double Bit = Now - State.Since - R.SnapSeconds; State.Phase == EOpenSeaSharkPhase::Biting && Bit > 0.0)
	{
		Turn.Yaw = FMath::Sin(Bit * 26.0) * 9.0 * FMath::Exp(-Bit * 1.2); // it shakes its head
	}
	const FQuat Lies = Turn.Quaternion();
	Body->SetRelativeTransform(FTransform(Lies, FVector::ZeroVector, FVector(R.Size)));
	const FQuat Across = Lies * FQuat(FVector::UpVector, UE_DOUBLE_HALF_PI);
	Jaws->SetRelativeLocationAndRotation(Lies.RotateVector(OpenSeaLocal::Mouth * R.Size) - Across.RotateVector(OpenSeaLocal::Lying), Across);
}

void AOpenSeaShark::SplashAt(const FVector& At, float Big) const
{
	FRYBurstParams Drops = FRYBurstParams::Splash(FMath::RoundToInt32(12.f + 16.f * Big));
	Drops.SizeCm = 4.f + 5.f * Big;
	Drops.Speed = 320.f + 320.f * Big;
	Drops.ConeDegrees = 50.f;
	Drops.Life = 0.9f;
	URYTactileFX::Burst(this, At, FVector::UpVector, Drops);
	URYTactileFX::Sound(this, URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SC_Fish_Splash.SC_Fish_Splash")), ERYProcSfx::Splash, At, 0.6f + 0.4f * Big, 0.85f - 0.25f * Big);
}

void AOpenSeaShark::ShowPhase()
{
	const int32 Wanted = static_cast<int32>(State.Phase);
	if (ShownPhase == Wanted || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	ShownPhase = Wanted;
	const bool bFresh = ServerNow() - State.Since < 1.0; // not for one who has just joined
	if (State.Phase == EOpenSeaSharkPhase::Charging && bFresh)
	{
		SplashAt(FVector(FVector2D(GetActorLocation()), SurfaceZ), 0.6f); // a stroke of the tail, and the fin goes under
	}
	else if (State.Phase == EOpenSeaSharkPhase::Biting)
	{
		bSnapped = !bFresh;
		if (IsValid(State.Prey) && State.Prey->FirstPersonCamera)
		{
			EyeFrom = State.Prey->FirstPersonCamera->GetComponentLocation();
		}
	}
}

void AOpenSeaShark::Draw(double Now, float Dt)
{
	const FOpenSeaSharkRow& R = FOpenSeaSharkRow::Get();
	const double T = Now - State.Since;
	const float Hard = OpenSeaLocal::Part(Word.Speed, R.ChargeSpeed);
	Stroke = FMath::Fmod(Stroke + Dt * (4.0 + 9.0 * Hard), UE_DOUBLE_TWO_PI);

	float ToJaw = 0.f;
	if (State.Phase == EOpenSeaSharkPhase::Charging && IsValid(State.Prey) && FVector::DistSquared(MouthAt(), State.Prey->GetActorLocation()) < FMath::Square(650.0))
	{
		ToJaw = R.JawDegrees;
	}
	else if (State.Phase == EOpenSeaSharkPhase::Biting)
	{
		ToJaw = T < R.SnapSeconds ? R.JawDegrees : -8.f;
		if (T >= R.SnapSeconds && !bSnapped)
		{
			bSnapped = true;
			SplashAt(FVector(FVector2D(MouthAt()), SurfaceZ), 1.f);
			URYTactileFX::Sound(this, URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SC_Mole_Whack.SC_Mole_Whack")), ERYProcSfx::Thud, MouthAt(), 1.f, 0.55f);
			URYTactileFX::ShakeNearby(this, MouthAt(), 1800.f, 1.4f);
		}
	}
	Jaw = FMath::FInterpConstantTo(Jaw, ToJaw, Dt, ToJaw < Jaw ? 480.f : 120.f);

	static const FName SwingName(TEXT("Swing"));
	static const FName JawName(TEXT("Jaw"));
	for (UMaterialInstanceDynamic* Skin : Skins)
	{
		if (Skin)
		{
			Skin->SetScalarParameterValue(SwingName, static_cast<float>(FMath::Sin(Stroke)) * R.SwingCm * (0.3f + 0.7f * Hard));
			Skin->SetScalarParameterValue(JawName, Jaw);
		}
	}

	const bool bOut = GetActorLocation().Z + OpenSeaLocal::Fin.Z * R.Size > SurfaceZ + 12.0;
	if (bOut != bFinOut)
	{
		bFinOut = bOut;
		LastFoam = GetActorLocation();
		if (T < 6.0 && State.Phase != EOpenSeaSharkPhase::Biting)
		{
			SplashAt(FVector(FVector2D(GetActorLocation()), SurfaceZ), 0.35f);
		}
	}
	LeaveFoam(Dt);
}

void AOpenSeaShark::LeaveFoam(float Dt)
{
	for (FPuff& Puff : Foam)
	{
		if (Puff.Age < 0.f || !Puff.Mesh)
		{
			continue;
		}
		Puff.Age += Dt;
		const float A = Puff.Age / OpenSeaLocal::FoamLife;
		if (A >= 1.f)
		{
			Puff.Age = -1.f;
			Puff.Mesh->SetVisibility(false);
			continue;
		}
		const float Size = FMath::Lerp(0.55f, 2.3f, FMath::Sqrt(A));
		Puff.Mesh->SetWorldScale3D(FVector(Size, Size, 1.f));
		if (Puff.Skin)
		{
			Puff.Skin->SetScalarParameterValue(TEXT("Opacity"), 0.65f * FMath::Pow(1.f - A, 1.5f));
		}
	}
	const double Every = FMath::Max(90.0, Word.Speed * OpenSeaLocal::FoamLife / OpenSeaLocal::MostFoam);
	if (!bFinOut || FVector::Dist2D(LastFoam, GetActorLocation()) < Every || !FoamMesh || !FoamMaterial)
	{
		return;
	}
	LastFoam = GetActorLocation();
	FPuff* Free = Foam.FindByPredicate([](const FPuff& Puff) { return Puff.Age < 0.f; });
	if (!Free && Foam.Num() < OpenSeaLocal::MostFoam)
	{
		UStaticMeshComponent* Mesh = NewObject<UStaticMeshComponent>(this);
		Mesh->SetStaticMesh(FoamMesh);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCastShadow(false);
		Mesh->SetMobility(EComponentMobility::Movable);
		Mesh->SetUsingAbsoluteLocation(true);
		Mesh->SetUsingAbsoluteRotation(true);
		Mesh->SetUsingAbsoluteScale(true);
		Mesh->RegisterComponent();
		Free = &Foam.AddDefaulted_GetRef();
		Free->Mesh = Mesh;
		Free->Skin = UMaterialInstanceDynamic::Create(FoamMaterial, Mesh);
		Mesh->SetMaterial(0, Free->Skin);
	}
	if (!Free)
	{
		return;
	}
	Free->Age = 0.f;
	Free->Mesh->SetWorldLocationAndRotation(FVector(FVector2D(GetActorLocation() - GetActorForwardVector() * 40.0), SurfaceZ + 3.0), FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f));
	Free->Mesh->SetWorldScale3D(FVector(0.55, 0.55, 1.0));
	Free->Mesh->SetVisibility(true);
}

void AOpenSeaShark::DrawForHim(double Now, float Dt)
{
	ACH_Prisoner* Him = IsValid(State.Prey) ? State.Prey.Get() : nullptr;
	APlayerController* PC = Him && Him->IsLocallyControlled() ? Cast<APlayerController>(Him->GetController()) : nullptr;
	if (!PC || !Him->FirstPersonCamera)
	{
		return;
	}
	if (!bTicksAfterHim)
	{
		bTicksAfterHim = true;
		AddTickPrerequisiteActor(Him); // it moves his eyes after he has
	}
	const FOpenSeaSharkRow& R = FOpenSeaSharkRow::Get();
	const double T = Now - State.Since;
	const bool bComing = State.Phase == EOpenSeaSharkPhase::Charging;
	if (bComing || State.Phase == EOpenSeaSharkPhase::Circling)
	{
		const float Near = bComing ? 1.f : Word.Closing / 255.f;
		if (Now >= NextBeat)
		{
			// Two beats close together, then a pause that gets shorter
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Him->FirstPersonCamera->GetComponentLocation(), FMath::Lerp(0.6f, 1.f, Near), bSecondBeat ? 0.36f : 0.42f);
			NextBeat = Now + (bSecondBeat ? (bComing ? 0.28 : FMath::Lerp(1.05, 0.45, static_cast<double>(Near))) : 0.17);
			bSecondBeat = !bSecondBeat;
		}
		if (bComing)
		{
			URYTactileFX::CameraTremor(Him, FMath::Clamp(1.f - static_cast<float>(FVector::Dist(MouthAt(), Him->GetActorLocation())) / 1500.f, 0.1f, 0.8f));
		}
		return;
	}
	if (State.Phase != EOpenSeaSharkPhase::Biting)
	{
		return;
	}
	if (T < R.SnapSeconds + 0.2 && !Him->IsThirdPerson())
	{
		// His eyes go from where they were in between its teeth, and he looks down its throat
		const float A = FMath::SmoothStep(0.f, 1.f, OpenSeaLocal::Part(T, R.SnapSeconds));
		const FVector In = Body->GetComponentTransform().TransformPosition(FVector(FMath::Lerp(175.f, 104.f, A), 0.f, -5.f));
		Him->FirstPersonCamera->SetWorldLocation(FMath::Lerp(EyeFrom, In, static_cast<double>(FMath::Min(1.f, OpenSeaLocal::Part(T, R.SnapSeconds) * 2.f))));
		Him->bDormEye = true; // his own tick puts them back
		FRotator View = FMath::RInterpTo(PC->GetControlRotation(), (-Body->GetForwardVector()).Rotation(), Dt, 16.f);
		View.Roll = 0.f;
		PC->SetControlRotation(View);
	}
	if (T >= R.SnapSeconds && !bDark && PC->PlayerCameraManager)
	{
		bDark = true;
		PC->PlayerCameraManager->StartCameraFade(0.f, 1.f, 0.1f, FLinearColor::Black, false, true);
		// The light comes back in the dorm, whatever becomes of the shark until then
		const float Opens = R.DarkSeconds;
		FTimerHandle Later;
		GetWorldTimerManager().SetTimer(Later, FTimerDelegate::CreateWeakLambda(PC, [PC, Opens]()
		{
			if (PC->PlayerCameraManager)
			{
				PC->PlayerCameraManager->StartCameraFade(1.f, 0.f, Opens, FLinearColor::Black, false, false);
			}
		}), FMath::Max(0.3f, static_cast<float>(R.BiteSeconds - T) + R.DarkSeconds), false);
	}
}
