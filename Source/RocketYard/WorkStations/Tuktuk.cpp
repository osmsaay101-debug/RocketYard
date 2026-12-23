#include "WorkStations/Tuktuk.h"

#include "Algo/Reverse.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"

namespace
{
	// Tools/Blender/build_tuktuk_g79.py, in cm; the origin is on the ground between the axles
	constexpr double FrontX = 110.0, RearX = -95.0, HalfTrack = 56.0, WheelR = 25.5;
	constexpr double WheelBase = FrontX - RearX;
	const FVector HeadAt(98.0, 0.0, 62.0);
	const FVector HeadAxis = FVector(-0.34, 0.0, 1.0).GetSafeNormal();
	const FVector HingeAt(-172.0, 0.0, 66.0);
	constexpr double BedFloor = 66.0;
	/** Behind this the bed begins */
	constexpr double BedFrom = -14.0;
	/** G-90: it rests on its side boards and the edge of the roof */
	constexpr float OnSide = 82.f;
	/** From here on the load slides off, and nobody holds on any more */
	constexpr float LoadGoes = 38.f, RidersGo = 48.f;
	constexpr float Gravity = 980.f;
	/** The box that must not run into anything: above kerbs and roots, below the roof */
	const FVector HullAt(-12.0, 0.0, 98.0);
	const FVector HullHalf(158.0, 70.0, 44.0);

	void Tell(const APawn* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Info)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}

	const ACH_Prisoner* LocalPrisoner(const UObject* Context)
	{
		const UWorld* World = Context ? Context->GetWorld() : nullptr;
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		return PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	}

	bool HandsAreFree(const ACH_Prisoner* Who)
	{
		return Who && !Who->IsTased() && !Who->IsGettingUp() && !Who->IsSeated() && !Who->IsAdminSpectating() && !Who->GetCarriedActor() && !Who->GetHeldFloppingFish();
	}
}

ATuktuk::ATuktuk()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	SetNetUpdateFrequency(30.f);
	PrimaryActorTick.bCanEverTick = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;
	auto Mesh = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Props/Tuktuk/SM_Tuktuk_%s.SM_Tuktuk_%s"), Name, Name)).Object;
	};
	auto Part = [this](const TCHAR* Name, UStaticMesh* Asset, USceneComponent* Parent, const FVector& At, bool bSolid = false)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Parent);
		C->SetStaticMesh(Asset);
		C->SetRelativeLocation(At);
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		if (bSolid)
		{
			C->SetCollisionProfileName(TEXT("BlockAllDynamic"));
		}
		else
		{
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		return C;
	};
	Cab = Part(TEXT("Cab"), Mesh(TEXT("Cab")), RootScene, FVector::ZeroVector, true);
	Bed = Part(TEXT("Bed"), Mesh(TEXT("Bed")), RootScene, FVector::ZeroVector, true);
	Gate = Part(TEXT("Gate"), Mesh(TEXT("Gate")), Bed, HingeAt);
	Bar = Part(TEXT("Bar"), Mesh(TEXT("Steer")), RootScene, HeadAt);
	UStaticMesh* WheelMesh = Mesh(TEXT("Wheel"));
	Wheels.Add(Part(TEXT("WheelFront"), WheelMesh, Bar, FVector(FrontX, 0.0, WheelR) - HeadAt));
	Wheels.Add(Part(TEXT("WheelLeft"), WheelMesh, RootScene, FVector(RearX, -HalfTrack, WheelR)));
	Wheels.Add(Part(TEXT("WheelRight"), WheelMesh, RootScene, FVector(RearX, HalfTrack, WheelR)));

	static const FVector SeatAt[NumSeats] = { FVector(31.0, -24.0, 43.0), FVector(31.0, 24.0, 43.0) };
	for (int32 i = 0; i < NumSeats; ++i)
	{
		USceneComponent* C = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("Seat_%d"), i));
		C->SetupAttachment(RootScene);
		C->SetRelativeLocation(SeatAt[i]);
		Seats.Add(C);
	}

	HeadLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("HeadLight"));
	HeadLight->SetupAttachment(RootScene);
	HeadLight->SetRelativeLocationAndRotation(FVector(148.0, 0.0, 88.0), FRotator(-7.f, 0.f, 0.f));
	HeadLight->SetIntensityUnits(ELightUnits::Candelas);
	HeadLight->SetIntensity(130.f);
	HeadLight->SetLightColor(FLinearColor(1.f, 0.86f, 0.62f));
	HeadLight->SetAttenuationRadius(2400.f);
	HeadLight->SetInnerConeAngle(3.f);
	HeadLight->SetOuterConeAngle(38.f);
	HeadLight->SetCastShadows(false);
	HeadLight->SetVisibility(false);

	Sensor = CreateDefaultSubobject<UBoxComponent>(TEXT("Sensor"));
	Sensor->SetupAttachment(RootScene);
	Sensor->SetRelativeLocation(FVector(25.0, 0.0, 110.0));
	Sensor->SetBoxExtent(FVector(40.0, 50.0, 50.0));
	Sensor->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Sensor->SetCollisionObjectType(ECC_Pawn);
	Sensor->SetCollisionResponseToAllChannels(ECR_Ignore);
	Sensor->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Overlap);
	Sensor->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Overlap);
	Sensor->SetGenerateOverlapEvents(true);
	Sensor->SetCanEverAffectNavigation(false);

	Engine = CreateDefaultSubobject<UAudioComponent>(TEXT("Engine"));
	Engine->SetupAttachment(RootScene);
	Engine->SetRelativeLocation(FVector(-22.0, 0.0, 40.0));
	Engine->bAutoActivate = false;
	static ConstructorHelpers::FObjectFinder<USoundBase> EngineFinder(TEXT("/Game/Audio/Environment/SFX_Tuktuk_Engine_Loop.SFX_Tuktuk_Engine_Loop"));
	Engine->SetSound(EngineFinder.Object);
	static ConstructorHelpers::FObjectFinder<USoundBase> HornFinder(TEXT("/Game/Audio/Environment/SFX_Tuktuk_Horn.SFX_Tuktuk_Horn"));
	HornSound = HornFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundAttenuation> FarFinder(TEXT("/Game/Audio/Environment/ATT_LoudEvents.ATT_LoudEvents"));
	FarSound = FarFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundAttenuation> NearFinder(TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits"));
	Engine->AttenuationSettings = NearFinder.Object;

	static ConstructorHelpers::FObjectFinder<UDataTable> TableFinder(TEXT("/Game/Data/DT_Tuktuk.DT_Tuktuk"));
	Table = TableFinder.Object;
}

void ATuktuk::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ATuktuk, Motion);
}

const FTuktukRow& ATuktuk::Settings() const
{
	static const FTuktukRow Plain;
	const FTuktukRow* Row = Table ? Table->FindRow<FTuktukRow>(TEXT("Default"), TEXT("Tuktuk"), false) : nullptr;
	return Row ? *Row : Plain;
}

float ATuktuk::ServerTime() const
{
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	return GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : 0.f;
}

void ATuktuk::SpawnParked(UWorld* World)
{
	const FTuktukRow& Set = GetDefault<ATuktuk>()->Settings();
	if (!World || Set.Park.IsZero())
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	World->SpawnActor<ATuktuk>(ATuktuk::StaticClass(), Set.Park, FRotator(0.f, Set.ParkYaw, 0.f), Params);
}

void ATuktuk::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		DebugPut(GetActorLocation(), GetActorRotation().Yaw);
	}
}

void ATuktuk::DebugPut(FVector Where, float Yaw)
{
	if (!HasAuthority())
	{
		return;
	}
	Now_ = FTuktukSim();
	Now_.At = Where;
	Now_.Rot = FRotator(0.f, Yaw, 0.f).Quaternion();
	Settle(Now_, 0.f, true);
	bPlaced = true;
	StillFor = 0.f;
	bThrown = bLanded = false;
	Send(true);
	Show(0.f);
}

void ATuktuk::Send(bool bNow)
{
	Motion.At = Now_.At;
	Motion.Rot = Now_.Rot.Rotator();
	Motion.Speed = Now_.Speed;
	Motion.Steer = Now_.Steer;
	Motion.Tip = Now_.Tip;
	Motion.Stand = Now_.Stand;
	Motion.Time = ServerTime();
	Motion.WishId = LastWishId;
	Motion.SinceWish = static_cast<float>(FMath::Clamp(GetWorld()->GetTimeSeconds() - WishAt, 0.0, 1.0));
	if (bNow)
	{
		ForceNetUpdate();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Who sits where
// ---------------------------------------------------------------------------------------------------------------------

ATuktuk* ATuktuk::RiddenBy(const ACH_Prisoner* Prisoner)
{
	return Prisoner && Prisoner->IsSeated() ? Cast<ATuktuk>(Prisoner->GetSeat()->GetOwner()) : nullptr;
}

ACH_Prisoner* ATuktuk::InSeat(int32 Seat) const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (It->IsSeated() && It->GetSeat() == Seats[Seat])
		{
			return *It;
		}
	}
	return nullptr;
}

bool ATuktuk::IsDriver(const ACH_Prisoner* Prisoner) const
{
	return Prisoner && Prisoner->IsSeated() && Prisoner->GetSeat() == Seats[0];
}

bool ATuktuk::WasUsedNow(AController* Who)
{
	const double Time = GetWorld()->GetTimeSeconds();
	double& Last = LastUse.FindOrAdd(Who, -100.0);
	if (Time - Last < 0.35)
	{
		return true;
	}
	Last = Time;
	return false;
}

bool ATuktuk::LooksAtBed(const ACH_Prisoner* Who, bool& bOutBed) const
{
	if (!Who)
	{
		return false;
	}
	FVector Start, End;
	Who->GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukAim), false, Who);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) || Hit.GetActor() != this)
	{
		return false;
	}
	bOutBed = GetActorTransform().InverseTransformPosition(Hit.ImpactPoint).X < BedFrom;
	return true;
}

void ATuktuk::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller, with free hands. How far: the server's own trace. How often: WasUsedNow.
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	bool bBed = false;
	if (!HasAuthority() || !HandsAreFree(Who) || !LooksAtBed(Who, bBed) || WasUsedNow(Interactor))
	{
		return;
	}
	if (Now_.Stand != ETuktukStand::Wheels)
	{
		if (Now_.Stand == ETuktukStand::Down && FMath::Abs(Now_.Tip) >= OnSide)
		{
			ThrowLoad(); // what was put on its side meanwhile
			Now_.Stand = ETuktukStand::Raising;
			Now_.TipSpeed = 0.f;
			StillFor = 0.f;
			Tell(Who, TEXT("Tuktuku kaldirdin. Virajda yavasla!"), ENotifySeverity::Success);
		}
		return;
	}
	if (bBed)
	{
		return; // the pieces on it are taken one by one
	}
	if (FMath::Abs(Now_.Speed) > 200.f)
	{
		return;
	}
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (!InSeat(i))
		{
			Who->SitInSeat(Seats[i], ERYSeatPose::Boat);
			Who->GetToolsComponent()->Server_EquipToolSlot(0); // the hands are on the bar
			if (i == 0)
			{
				Wish = FVector2D::ZeroVector;
				WishAt = -100.0;
				Tell(Who, FString::Printf(TEXT("W gaz, S fren ve geri, A / D direksiyon. %s korna, %s iner."), *RYUseKeys::Tag(ERYUse::Use), *RYUseKeys::Tag(ERYUse::Ride)), ENotifySeverity::Info);
			}
			return;
		}
	}
	Tell(Who, TEXT("Iki koltuk da dolu. Kasaya atlayabilirsin."), ENotifySeverity::Info);
}

void ATuktuk::SeatKey(ACH_Prisoner* Rider)
{
	// Who and where: only somebody who sits in it. How often: WasUsedNow.
	if (!HasAuthority() || RiddenBy(Rider) != this || Rider->IsTased() || WasUsedNow(Rider->GetController()))
	{
		return;
	}
	if (IsDriver(Rider))
	{
		Multicast_Horn();
	}
}

void ATuktuk::GetOff(ACH_Prisoner* Rider)
{
	if (!HasAuthority() || RiddenBy(Rider) != this)
	{
		return;
	}
	const bool bDriver = IsDriver(Rider);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukOff), false, Rider);
	const FTransform Level(Now_.Rot, Now_.At); // without the lean of G-90
	FVector Best = Level.TransformPosition(FVector(31.0, 0.0, 310.0)); // on the roof if it is walled in
	const bool bFalling = Now_.Stand == ETuktukStand::Down;
	const double First = bFalling ? (Now_.Tip > 0.f ? 1.0 : -1.0) : bDriver ? -1.0 : 1.0; // never where it comes down
	const FVector Spots[] = { FVector(40.0, First * 125.0, 0.0), FVector(40.0, -First * 125.0, 0.0), FVector(-235.0, 0.0, 0.0), FVector(215.0, 0.0, 0.0) };
	for (const FVector& Spot : Spots)
	{
		if (bFalling && Spot.Y * First < 0.0)
		{
			continue;
		}
		const FVector Beside = Level.TransformPosition(Spot);
		FHitResult Ground;
		if (!GetWorld()->LineTraceSingleByChannel(Ground, Beside + FVector(0.0, 0.0, 120.0), Beside - FVector(0.0, 0.0, 150.0), ECC_Pawn, Params))
		{
			continue;
		}
		const FVector Stand = Ground.ImpactPoint + FVector(0.0, 0.0, 96.0);
		if (!GetWorld()->OverlapBlockingTestByChannel(Stand, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(38.f, 86.f), Params))
		{
			Best = Stand;
			break;
		}
	}
	const FVector Going = Now_.Rot.GetForwardVector() * Now_.Speed * 0.6 + (bFalling ? Now_.Rot.GetRightVector() * First * 180.0 + FVector(0.0, 0.0, 240.0) : FVector::ZeroVector);
	Rider->LeaveSeat();
	Rider->SetActorLocation(Best, false, nullptr, ETeleportType::TeleportPhysics);
	Rider->GetCharacterMovement()->StopMovementImmediately();
	if (Going.Size() > 150.0)
	{
		Rider->LaunchCharacter(Going, true, false);
	}
	if (bDriver)
	{
		Wish = FVector2D::ZeroVector;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Driving
// ---------------------------------------------------------------------------------------------------------------------

void ATuktuk::AddLocalWish(FVector2D InWish)
{
	LocalWish = InWish;
}

void ATuktuk::ServerWish(ACH_Prisoner* From, uint8 Id, float Gas, float Turn)
{
	// Who and where: only the one in the driver's seat. How often: 60 a second, the rest is dropped.
	const double Time = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !IsDriver(From) || From->IsTased())
	{
		return;
	}
	WishBudget = FMath::Min(20.f, WishBudget + static_cast<float>(Time - WishBudgetAt) * 60.f);
	WishBudgetAt = Time;
	if (WishBudget < 1.f)
	{
		return;
	}
	WishBudget -= 1.f;
	if (Time - WishAt < 1.0 && static_cast<int8>(Id - LastWishId) <= 0)
	{
		return; // overtaken on the way
	}
	Wish = FVector2D(FMath::IsFinite(Turn) ? FMath::Clamp(Turn, -1.f, 1.f) : 0.f, FMath::IsFinite(Gas) ? FMath::Clamp(Gas, -1.f, 1.f) : 0.f);
	LastWishId = Id;
	WishAt = Time;
}

FCollisionQueryParams ATuktuk::QueryParams() const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukDrive), false, this);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It); // people and guards are pushed aside, not driven against
	}
	return Params;
}

bool ATuktuk::Blocked(const FVector& From, const FVector& To, const FQuat& Rot, FHitResult& Out) const
{
	const FVector Up = Rot.RotateVector(HullAt);
	return GetWorld()->SweepSingleByChannel(Out, From + Up, To + Up, Rot, ECC_Pawn, FCollisionShape::MakeBox(HullHalf), QueryParams());
}

void ATuktuk::Settle(FTuktukSim& S, float Dt, bool bAtOnce) const
{
	static const FVector Feet[3] = { FVector(FrontX, 0.0, 0.0), FVector(RearX, -HalfTrack, 0.0), FVector(RearX, HalfTrack, 0.0) };
	const FCollisionQueryParams Params = QueryParams();
	FCollisionResponseParams NoPawns;
	NoPawns.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	FVector P[3];
	int32 Found = 0;
	for (int32 i = 0; i < 3; ++i)
	{
		P[i] = S.At + S.Rot.RotateVector(Feet[i]);
		FHitResult Hit;
		if (GetWorld()->LineTraceSingleByChannel(Hit, P[i] + FVector(0.0, 0.0, bAtOnce ? 200.0 : 62.0), P[i] - FVector(0.0, 0.0, bAtOnce ? 400.0 : 160.0), ECC_Pawn, Params, NoPawns))
		{
			P[i].Z = Hit.ImpactPoint.Z;
			++Found;
		}
		else
		{
			P[i].Z -= 160.0;
		}
	}
	const FVector Rear = (P[1] + P[2]) * 0.5;
	const double GroundZ = FMath::Lerp(Rear.Z, P[0].Z, -RearX / WheelBase);
	const FQuat Lie = FRotationMatrix::MakeFromXY((P[0] - Rear).GetSafeNormal(), (P[2] - P[1]).GetSafeNormal()).ToQuat();
	if (bAtOnce)
	{
		if (Found > 0)
		{
			S.At.Z = GroundZ;
			S.Rot = Lie;
		}
		S.bGrounded = Found > 0;
		return;
	}
	const double Gap = S.At.Z - GroundZ;
	S.bGrounded = Found > 0 && Gap < 14.0 && S.FallSpeed < 60.f;
	if (S.bGrounded)
	{
		S.FallSpeed = 0.f;
		S.At.Z = FMath::FInterpConstantTo(S.At.Z, GroundZ, Dt, 250.0 + FMath::Abs(S.Speed) * 1.2);
	}
	else
	{
		S.FallSpeed = FMath::Min(S.FallSpeed + 980.f * Dt, 3000.f);
		S.At.Z -= S.FallSpeed * Dt;
		if (Found > 0 && S.At.Z <= GroundZ)
		{
			S.At.Z = GroundZ;
			S.FallSpeed = 0.f;
			S.bGrounded = true;
		}
	}
	// It follows the ground, but its nose never points straight up a wall
	if (Found == 3 && Lie.GetUpVector().Z > 0.6)
	{
		S.Rot = FQuat::Slerp(S.Rot, Lie, FMath::Clamp(Dt * 13.f, 0.f, 1.f)).GetNormalized();
	}
}

float ATuktuk::Step(FTuktukSim& S, float Gas, float Turn, bool bHandBrake, float Dt) const
{
	// The same small steps on a fast and on a slow machine
	const int32 Parts = FMath::Clamp(FMath::CeilToInt(Dt / 0.02f), 1, 8);
	float Hit = 0.f;
	for (int32 i = 0; i < Parts; ++i)
	{
		Hit = FMath::Max(Hit, SubStep(S, Gas, Turn, bHandBrake, FMath::Min(Dt, 0.16f) / Parts));
	}
	return Hit;
}

float ATuktuk::SubStep(FTuktukSim& S, float Gas, float Turn, bool bHandBrake, float Dt) const
{
	const FTuktukRow& Set = Settings();
	const float Top = Set.MaxSpeed * FMath::Lerp(1.f, Set.FullLoadPace, Full);
	if (S.Stand != ETuktukStand::Wheels)
	{
		Gas = Turn = 0.f; // it slides to a stop
		bHandBrake = true;
	}
	if (S.bGrounded)
	{
		if (bHandBrake)
		{
			S.Speed = FMath::FInterpConstantTo(S.Speed, 0.f, Dt, Set.Braking);
		}
		else
		{
			const float Goal = Gas > 0.f ? Gas * Top : Gas * Set.ReverseSpeed;
			const bool bAgainst = Gas != 0.f && S.Speed * Gas < 0.f;
			// Uphill the engine works harder, downhill it helps
			const float Hill = static_cast<float>(S.Rot.GetForwardVector().Z) * 520.f;
			const float Rate = bAgainst ? Set.Braking : Gas != 0.f ? FMath::Max(120.f, Set.Acceleration - Hill * FMath::Sign(Gas)) : Set.Drag;
			S.Speed = FMath::FInterpConstantTo(S.Speed, bAgainst ? 0.f : Goal, Dt, Rate);
		}
	}
	const float Fast = FMath::Clamp(FMath::Abs(S.Speed) / FMath::Max(1.f, Set.MaxSpeed), 0.f, 1.f);
	S.Steer = FMath::FInterpTo(S.Steer, Turn * FMath::Lerp(Set.SteerSlow, Set.SteerFast, FMath::Sqrt(Fast)), Dt, 6.f);

	float Bang = 0.f;
	if (FMath::Abs(S.Speed) > 0.5f)
	{
		// The rear axle runs where it points, the front wheel turns the rest round it
		const FVector Ahead = S.Rot.GetForwardVector();
		const float YawBy = FMath::RadiansToDegrees(S.Speed * Dt / static_cast<float>(WheelBase) * FMath::Tan(FMath::DegreesToRadians(S.Steer)));
		const FQuat NewRot = (FQuat(FVector::UpVector, FMath::DegreesToRadians(YawBy)) * S.Rot).GetNormalized();
		const FVector RearNow = S.At + Ahead * RearX + Ahead * (S.Speed * Dt);
		const FVector Goal = RearNow - NewRot.GetForwardVector() * RearX;
		FHitResult Hit;
		if (!Blocked(S.At, Goal, NewRot, Hit))
		{
			S.At = Goal;
			S.Rot = NewRot;
		}
		else
		{
			const FVector Flat = FVector(Hit.Normal.X, Hit.Normal.Y, 0.0).GetSafeNormal();
			const float Against = -static_cast<float>(FVector::DotProduct(Ahead * FMath::Sign(S.Speed), Flat));
			if (Hit.bStartPenetrating)
			{
				// The turned box would stand in something: keep the old direction, and slip out if even that is stuck
				FHitResult Old;
				if (!Blocked(S.At, Goal, S.Rot, Old))
				{
					S.At = Goal;
				}
				else
				{
					if (Old.bStartPenetrating)
					{
						S.At += FVector(Old.Normal.X, Old.Normal.Y, 0.0) * FMath::Min(Old.PenetrationDepth + 0.5f, 6.f);
					}
					Bang = FMath::Abs(S.Speed);
					S.Speed *= -0.15f;
				}
			}
			else
			{
				const FVector Way = Goal - S.At;
				S.At += Way * FMath::Max(0.f, Hit.Time - 0.02f);
				if (Against > 0.55f)
				{
					Bang = FMath::Abs(S.Speed);
					S.Speed *= -0.2f;
				}
				else
				{
					// Along the wall
					const FVector Rest = FVector::VectorPlaneProject(Way * (1.f - Hit.Time), Flat) + Flat * 0.3;
					FHitResult Second;
					if (!Blocked(S.At, S.At + Rest, S.Rot, Second))
					{
						S.At += Rest;
					}
					S.Speed *= FMath::Pow(0.25f, Dt);
				}
			}
		}
	}
	Settle(S, Dt, false);
	Lean(S, Dt);
	return Bang;
}

void ATuktuk::Lean(FTuktukSim& S, float Dt) const
{
	const FTuktukRow& Set = Settings();
	if (S.Stand == ETuktukStand::Raising)
	{
		S.Tip = FMath::FInterpConstantTo(S.Tip, 0.f, Dt, 95.f);
		S.Stand = S.Tip == 0.f ? ETuktukStand::Wheels : S.Stand;
		return;
	}
	if (S.Stand == ETuktukStand::Down)
	{
		const float Way = S.Tip < 0.f ? -1.f : 1.f;
		S.TipSpeed = FMath::Abs(S.Tip) >= OnSide ? 0.f : S.TipSpeed + Way * 420.f * Dt;
		S.Tip = FMath::Clamp(S.Tip + S.TipSpeed * Dt, -OnSide, OnSide);
		return;
	}
	// The bend pulls outwards, a slope downhill; the weight holds against it until the wheel is over the edge
	const float Limit = FMath::Max(100.f, FMath::Lerp(Set.TipLimit, Set.TipLimitFull, Full));
	const float Edge = FMath::RadiansToDegrees(FMath::Atan(Limit / Gravity));
	float Pull = S.bGrounded ? FMath::Square(S.Speed) * FMath::Tan(FMath::DegreesToRadians(S.Steer)) / static_cast<float>(WheelBase) : 0.f;
	if (FMath::Abs(S.Speed) > 200.f)
	{
		Pull += static_cast<float>(S.Rot.GetRightVector().Z) * Gravity * 0.25f;
	}
	const float Way = S.Tip != 0.f ? FMath::Sign(S.Tip) : FMath::Sign(Pull);
	const float Angle = FMath::DegreesToRadians(FMath::Abs(S.Tip));
	const float Over = Pull * Way * FMath::Cos(Angle) - (Limit * FMath::Cos(Angle) - Gravity * FMath::Sin(Angle));
	if (S.Tip == 0.f && Over <= 0.f)
	{
		S.TipSpeed = 0.f;
		return;
	}
	S.TipSpeed += Way * Over * Set.TipQuick * Dt;
	S.Tip += S.TipSpeed * Dt;
	if (S.Tip * Way <= 0.f)
	{
		S.Tip = S.TipSpeed = 0.f; // back on all wheels
	}
	else if (FMath::Abs(S.Tip) > Edge)
	{
		if (HasAuthority())
		{
			S.Stand = ETuktukStand::Down;
		}
		else
		{
			S.Tip = Way * Edge; // whether it falls is the server's word
			S.TipSpeed = 0.f;
		}
	}
}

FTransform ATuktuk::PlaceOf(const FTuktukSim& S)
{
	const FTransform Level(S.Rot, S.At);
	if (S.Tip == 0.f)
	{
		return Level;
	}
	const FVector Edge(0.0, S.Tip > 0.f ? -HalfTrack : HalfTrack, 0.0);
	return FTransform(-Edge) * FTransform(FQuat(FVector::ForwardVector, FMath::DegreesToRadians(S.Tip)), Edge) * Level;
}

void ATuktuk::ThrowLoad()
{
	TArray<ACaveOddity*> On;
	ACaveOddity::GoodsOn(this, On);
	const FVector Out = Now_.Rot.GetRightVector() * (Now_.Tip > 0.f ? -1.0 : 1.0);
	for (ACaveOddity* Piece : On)
	{
		Piece->Spill(Now_.Rot.GetForwardVector() * Now_.Speed * 0.8 + Out * FMath::FRandRange(120.0, 280.0) + FVector(0.0, 0.0, FMath::FRandRange(40.0, 160.0)));
	}
}

void ATuktuk::ServerTip()
{
	if (Now_.Stand != ETuktukStand::Down)
	{
		bThrown = bLanded = false;
		return;
	}
	const float Far = FMath::Abs(Now_.Tip);
	if (!bThrown && Far > LoadGoes)
	{
		bThrown = true;
		ThrowLoad();
	}
	for (int32 i = 0; Far > RidersGo && i < NumSeats; ++i)
	{
		if (ACH_Prisoner* Rider = InSeat(i))
		{
			GetOff(Rider);
			Tell(Rider, FString::Printf(TEXT("Cok sert dondun, tuktuk devrildi! %s ile kaldir."), *RYUseKeys::Tag(ERYUse::Ride)), ENotifySeverity::Danger);
		}
	}
	if (!bLanded && Far >= OnSide)
	{
		bLanded = true;
		Multicast_Bump(Now_.At + Now_.Rot.RotateVector(FVector(0.0, Now_.Tip > 0.f ? -120.0 : 120.0, 20.0)), 1.f);
	}
}

void ATuktuk::ServerTick(float Dt)
{
	ACH_Prisoner* Driver = InSeat(0);
	const double Time = GetWorld()->GetTimeSeconds();
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (ACH_Prisoner* Rider = InSeat(i); Rider && Rider->IsTased())
		{
			GetOff(Rider); // knocked down: he falls out
			Driver = i == 0 ? nullptr : Driver;
		}
	}
	if (Driver && Driver->IsLocallyControlled())
	{
		Wish = FVector2D(FMath::Clamp(LocalWish.X, -1.0, 1.0), FMath::Clamp(LocalWish.Y, -1.0, 1.0));
		WishAt = Time;
	}
	LocalWish = FVector2D::ZeroVector;
	if (Time - WishAt > 0.5)
	{
		Wish = FVector2D::ZeroVector; // the line is dead: let it roll out
	}
	StillFor = FMath::Abs(Now_.Speed) < 1.f && Now_.bGrounded && FMath::Abs(Now_.Steer) < 0.5f && Wish.IsNearlyZero()
		&& Now_.Stand != ETuktukStand::Raising && (Now_.Stand == ETuktukStand::Down ? FMath::Abs(Now_.Tip) >= OnSide : Now_.Tip == 0.f) ? StillFor + Dt : 0.f;
	if (StillFor > 0.6f)
	{
		return; // parked: costs nothing
	}
	Full = LoadShare();
	const float Bang = Step(Now_, Wish.Y, Wish.X, !Driver, Dt);
	ServerTip();
	if (Bang > 220.f)
	{
		Multicast_Bump(Now_.At + Now_.Rot.RotateVector(FVector(140.0, 0.0, 70.0)), FMath::Clamp(Bang / 800.f, 0.2f, 1.f));
	}
	ServerHits();
	ServerSea();
	Send(false);
}

void ATuktuk::ServerHits()
{
	const float Fast = FMath::Abs(Now_.Speed);
	if (Fast < 15.f)
	{
		return;
	}
	const float Time = ServerTime();
	const double Sign = FMath::Sign(Now_.Speed);
	const FTransform Here(Now_.Rot, Now_.At);
	const FVector Way = Now_.Rot.GetForwardVector() * Sign;
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(*It);
		const FVector Off = Here.InverseTransformPosition(It->GetActorLocation());
		const double Ahead = Off.X * Sign;
		const double Nose = Sign > 0.0 ? 147.0 : 175.0;
		// Whoever sits in it or stands on the bed rides along
		if ((Prisoner && (Prisoner->IsSeated() || Prisoner->IsAdminSpectating())) || Off.Z < -30.0 || Off.Z > 145.0 || Ahead < Nose - 90.0 || Ahead > Nose + 45.0 + Fast * 0.05 || FMath::Abs(Off.Y) > 98.0)
		{
			continue;
		}
		float& Last = HitAt.FindOrAdd(*It, -100.f);
		if (Time - Last < (Fast < 250.f ? 0.4f : 1.2f))
		{
			continue;
		}
		Last = Time;
		const FVector Across = Now_.Rot.GetRightVector() * (Off.Y < 0.0 ? -1.0 : 1.0);
		if (Fast < 250.f)
		{
			It->LaunchCharacter(Across * 260.0 + Way * Fast + FVector(0.0, 0.0, 60.0), true, true);
			continue;
		}
		const float Hard = FMath::Clamp(Fast / 600.f, 0.5f, 1.4f);
		// As fast ahead as the tuktuk itself: he flies out to the side before it reaches him, and does not land on its roof
		It->LaunchCharacter(Across * 460.0 * Hard + Way * (Fast + 60.0) + FVector(0.0, 0.0, 200.0), true, true);
		Multicast_Bump(It->GetActorLocation(), 0.5f * Hard);
		Tell(Prisoner, TEXT("Tuktuk carpti! Yoldan cekil."), ENotifySeverity::Danger);
	}
}

void ATuktuk::ServerSea()
{
	const float Time = ServerTime();
	if (Time < NextSeaCheck && NextSeaCheck < Time + 2.f)
	{
		return;
	}
	NextSeaCheck = Time + 0.25f;
	if (SeaZ == -BIG_NUMBER)
	{
		SeaZ = USeaWaterLibrary::GetSeaLevelZ(this);
	}
	if (Now_.At.Z > SeaZ - 75.0)
	{
		if (Now_.bGrounded && Now_.At.Z > SeaZ + 30.0 && (Time >= NextDry || NextDry > Time + 5.f))
		{
			NextDry = Time + 1.f;
			if (Dry.Num() >= 3)
			{
				Dry.RemoveAt(0);
			}
			Dry.Add(FTransform(Now_.Rot, Now_.At));
		}
		return;
	}
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (ACH_Prisoner* Rider = InSeat(i))
		{
			const FVector From = Rider->GetActorLocation();
			Rider->LeaveSeat();
			Rider->SetActorLocation(FVector(From.X, From.Y, FMath::Max<double>(From.Z, SeaZ + 20.0)), false, nullptr, ETeleportType::TeleportPhysics);
			Tell(Rider, TEXT("Tuktuk denize dustu! Dustugu yerin yakinina cekildi."), ENotifySeverity::Warning);
		}
	}
	// Not to the parking place beside the quota box: the sea would be the fastest delivery on the island
	const FTransform Back = Dry.Num() > 0 ? Dry[0] : FTransform(FRotator(0.f, Settings().ParkYaw, 0.f), Settings().Park);
	Dry.Reset();
	DebugPut(Back.GetLocation(), Back.Rotator().Yaw);
}

void ATuktuk::OnRep_Motion()
{
	if (!bPlaced)
	{
		bPlaced = true;
		Now_.At = Motion.At;
		Now_.Rot = Motion.Rot.Quaternion();
		Now_.Speed = Motion.Speed;
		Now_.Steer = Motion.Steer;
	}
	if (bWasDriving)
	{
		Now_.Stand = Motion.Stand;
		Now_.Tip += (Motion.Tip - Now_.Tip) * (Motion.Stand == ETuktukStand::Wheels ? 0.1f : 0.5f);
	}
	if (!bWasDriving || Past.Num() < 2 || SentAt[Motion.WishId] <= 0.0)
	{
		return;
	}
	// Where was I when I had that wish for that long? The difference to the server's place is my mistake
	const double When = SentAt[Motion.WishId] + Motion.SinceWish;
	int32 i = Past.Num() - 1;
	while (i > 0 && Past[i - 1].Time > When)
	{
		--i;
	}
	const FPast& B = Past[i];
	const FPast& A = Past[FMath::Max(0, i - 1)];
	const float T = B.Time > A.Time ? static_cast<float>(FMath::Clamp((When - A.Time) / (B.Time - A.Time), 0.0, 1.0)) : 1.f;
	FVector Off = Motion.At - FMath::Lerp(A.At, B.At, T);
	float YawOff = FRotator::NormalizeAxis(Motion.Rot.Yaw - (A.Yaw + FRotator::NormalizeAxis(B.Yaw - A.Yaw) * T));
	float SpeedOff = Motion.Speed - FMath::Lerp(A.Speed, B.Speed, T);
	const float Pull = Off.Size() > 250.0 ? 1.f : 0.15f;
	Off *= Pull;
	YawOff *= Pull;
	SpeedOff *= Pull;
	Now_.At += Off;
	Now_.Rot = (FQuat(FVector::UpVector, FMath::DegreesToRadians(YawOff)) * Now_.Rot).GetNormalized();
	Now_.Speed += SpeedOff;
	for (FPast& Each : Past)
	{
		Each.At += Off;
		Each.Yaw += YawOff;
		Each.Speed += SpeedOff;
	}
}

void ATuktuk::GuestDrive(float Dt)
{
	const double Time = FPlatformTime::Seconds();
	const FVector2D Mine(FMath::Clamp(LocalWish.X, -1.0, 1.0), FMath::Clamp(LocalWish.Y, -1.0, 1.0));
	LocalWish = FVector2D::ZeroVector;
	if (!bWasDriving)
	{
		bWasDriving = true;
		Past.Reset();
		FMemory::Memzero(SentAt, sizeof(SentAt));
		WishId = Motion.WishId;
		NextWish = 0.0;
	}
	if (Time >= NextWish)
	{
		NextWish = Time + 1.0 / 30.0;
		SentAt[++WishId] = Time;
		if (const ACH_Prisoner* Me = LocalPrisoner(this))
		{
			Me->GetInteractionComponent()->Server_TuktukWish(WishId, static_cast<float>(Mine.Y), static_cast<float>(Mine.X));
		}
	}
	Full = LoadShare();
	Step(Now_, static_cast<float>(Mine.Y), static_cast<float>(Mine.X), false, Dt);
	Past.Add({ Time, Now_.At, static_cast<float>(Now_.Rot.Rotator().Yaw), Now_.Speed });
	while (Past.Num() > 2 && Time - Past[0].Time > 1.5)
	{
		Past.RemoveAt(0, EAllowShrinking::No);
	}
}

void ATuktuk::GuestFollow(float Dt)
{
	bWasDriving = false;
	const float Late = FMath::Abs(Motion.Speed) > 1.f ? FMath::Clamp(ServerTime() - Motion.Time, 0.f, 0.3f) : 0.f;
	const FQuat Was = Motion.Rot.Quaternion();
	const float YawBy = Motion.Speed * Late / static_cast<float>(WheelBase) * FMath::Tan(FMath::DegreesToRadians(Motion.Steer));
	const FQuat Goal = FQuat(FVector::UpVector, YawBy) * Was;
	const FVector At = FVector(Motion.At) + FQuat(FVector::UpVector, YawBy * 0.5f).RotateVector(Was.GetForwardVector()) * (Motion.Speed * Late);
	const bool bJump = FVector::DistSquared(At, Now_.At) > FMath::Square(500.0);
	const float K = bJump ? 1.f : 1.f - FMath::Exp(-14.f * Dt);
	Now_.At = FMath::Lerp(Now_.At, At, K);
	Now_.Rot = FQuat::Slerp(Now_.Rot, Goal, K).GetNormalized();
	Now_.Speed = FMath::Lerp(Now_.Speed, Motion.Speed, K);
	Now_.Steer = FMath::Lerp(Now_.Steer, Motion.Steer, K);
	Now_.Tip = FMath::Abs(Now_.Tip - Motion.Tip) < 0.05f ? Motion.Tip : FMath::Lerp(Now_.Tip, Motion.Tip, K);
	Now_.Stand = Motion.Stand;
}

void ATuktuk::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bPlaced)
	{
		return;
	}
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (ACH_Prisoner* Rider = InSeat(i))
		{
			Rider->AddTickPrerequisiteActor(this); // he follows his seat after it has moved, not a frame later
		}
	}
	if (HasAuthority())
	{
		ServerTick(DeltaSeconds);
	}
	else if (const ACH_Prisoner* Me = LocalPrisoner(this); IsDriver(Me))
	{
		GuestDrive(DeltaSeconds);
	}
	else
	{
		GuestFollow(DeltaSeconds);
	}
	Show(DeltaSeconds);
}

// ---------------------------------------------------------------------------------------------------------------------
// What one sees and hears
// ---------------------------------------------------------------------------------------------------------------------

void ATuktuk::Show(float Dt)
{
	const FTransform At = PlaceOf(Now_);
	if (!GetActorTransform().Equals(At, 0.01))
	{
		SetActorTransform(At);
	}
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	// The one who sits in it looks along with it
	const float Yaw = static_cast<float>(Now_.Rot.Rotator().Yaw);
	const ACH_Prisoner* Me = LocalPrisoner(this);
	const bool bMine = Me && RiddenBy(Me) == this;
	if (const float By = FRotator::NormalizeAxis(Yaw - LastYaw); bMine && Dt > 0.f && FMath::Abs(By) < 20.f && By != 0.f)
	{
		if (AController* C = Me->GetController())
		{
			C->SetControlRotation(C->GetControlRotation() + FRotator(0.f, By, 0.f));
		}
	}
	LastYaw = Yaw;

	Bar->SetRelativeRotation(FQuat(HeadAxis, FMath::DegreesToRadians(Now_.Steer)));
	Rolled = FMath::Fmod(Rolled + FMath::RadiansToDegrees(Now_.Speed * Dt / static_cast<float>(WheelR)), 360.f);
	// The wheel's good side is its left one: the right wheel is turned round, so it rolls the other way in its own eyes
	Wheels[0]->SetRelativeRotation(FRotator(-Rolled, 0.f, 0.f));
	Wheels[1]->SetRelativeRotation(FRotator(-Rolled, 0.f, 0.f));
	Wheels[2]->SetRelativeRotation(FQuat(FVector::UpVector, UE_PI) * FRotator(Rolled, 0.f, 0.f).Quaternion());

	const bool bDriven = InSeat(0) != nullptr;
	const float WantOpen = bDriven || FMath::Abs(Now_.Speed) > 5.f ? 0.f : 1.f;
	if (GateOpen != WantOpen)
	{
		GateOpen = FMath::FInterpConstantTo(GateOpen, WantOpen, FMath::Max(Dt, 0.001f), 2.2f);
		Gate->SetRelativeRotation(FRotator(86.f * FMath::InterpEaseInOut(0.f, 1.f, GateOpen, 2.f), 0.f, 0.f));
	}

	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	HeadLight->SetVisibility(bDriven && GS && GS->CurrentPhase == EDayPhase::Night);

	if (bDriven != Engine->IsPlaying() && Engine->Sound)
	{
		if (bDriven)
		{
			Engine->FadeIn(0.25f);
		}
		else if (!Engine->IsPlaying() || Engine->GetPlayState() != EAudioComponentPlayState::FadingOut)
		{
			Engine->FadeOut(0.5f, 0.f);
		}
	}
	if (bDriven)
	{
		const float Fast = FMath::Clamp(FMath::Abs(Now_.Speed) / 900.f, 0.f, 1.f);
		Engine->SetPitchMultiplier(0.85f + 1.05f * Fast);
		Engine->SetVolumeMultiplier(0.55f + 0.35f * Fast);
		const float Time = GetWorld()->GetTimeSeconds();
		if (Time >= NextSmoke && URYTactileFX::ShowsCosmetics(this))
		{
			NextSmoke = Time + FMath::Lerp(0.9f, 0.35f, Fast);
			URYTactileFX::Burst(this, At.TransformPosition(FVector(-64.0, -68.0, 27.0)), -At.GetUnitAxis(EAxis::Y), FRYBurstParams::Smoke(FLinearColor(0.22f, 0.22f, 0.23f), 1));
		}
		if (bMine && Fast > 0.05f)
		{
			URYTactileFX::CameraTremor(const_cast<ACH_Prisoner*>(Me), 0.10f + 0.12f * Fast);
		}
	}
}

void ATuktuk::Multicast_Horn_Implementation()
{
	if (HornSound && GetNetMode() != NM_DedicatedServer)
	{
		UGameplayStatics::PlaySoundAtLocation(this, HornSound, GetActorTransform().TransformPosition(FVector(90.0, 0.0, 110.0)), 0.9f, FMath::FRandRange(0.97f, 1.03f), 0.f, FarSound);
	}
}

void ATuktuk::Multicast_Bump_Implementation(FVector_NetQuantize Loc, float Strength)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Loc, Strength, FMath::FRandRange(0.7f, 0.85f));
	URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Dust());
	if (const ACH_Prisoner* Me = LocalPrisoner(this); Me && RiddenBy(Me) == this)
	{
		URYTactileFX::CameraTremor(const_cast<ACH_Prisoner*>(Me), Strength);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The bed
// ---------------------------------------------------------------------------------------------------------------------

int32 ATuktuk::CountLoad() const
{
	TArray<ACaveOddity*> On;
	ACaveOddity::GoodsOn(this, On);
	return On.Num();
}

float ATuktuk::LoadShare() const
{
	return FMath::Clamp(static_cast<float>(CountLoad()) / FMath::Max(1, Settings().Capacity), 0.f, 1.f);
}

bool ATuktuk::IsBedAt(const FVector& Point) const
{
	return Now_.Stand == ETuktukStand::Wheels && GetActorTransform().InverseTransformPosition(Point).X < BedFrom;
}

bool ATuktuk::FindRoom(const FVector& Half, const AActor* Ignore, FTransform& Out) const
{
	// Inside the boards: from the front wall to the gate, up to an arm's length above the floor
	constexpr double Front = -26.0, Back = -168.0, Side = 65.0, High = 105.0, Gap = 1.0;
	const FTransform Here = Bed->GetComponentTransform();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukRoom), false, Ignore);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It);
	}
	double Lowest = High;
	for (const bool bTurned : { false, true })
	{
		const double A = (bTurned ? Half.Y : Half.X) + Gap, B = (bTurned ? Half.X : Half.Y) + Gap;
		if (2.0 * A > Front - Back || B > Side)
		{
			continue;
		}
		const int32 Rows = FMath::FloorToInt((Front - Back) / (2.0 * A)), Files = FMath::Max(1, FMath::FloorToInt(Side / B));
		const FQuat Rot = Here.GetRotation() * FRotator(0.f, bTurned ? 90.f : 0.f, 0.f).Quaternion();
		for (int32 Row = 0; Row < Rows; ++Row)
		{
			for (int32 File = 0; File < Files; ++File)
			{
				const FVector Over(Front - A * (2 * Row + 1), (File - (Files - 1) * 0.5) * 2.0 * B, BedFloor + High + Half.Z);
				const FVector From = Here.TransformPosition(Over), To = Here.TransformPosition(FVector(Over.X, Over.Y, BedFloor + Half.Z - 2.0));
				FHitResult Down, Under;
				if (!GetWorld()->SweepSingleByChannel(Down, From, To, Rot, ECC_WorldStatic, FCollisionShape::MakeBox(Half - FVector(0.4)), Params) || Down.bStartPenetrating)
				{
					continue;
				}
				const double Height = Here.InverseTransformPosition(Down.Location).Z - Half.Z - BedFloor;
				// A little lower is no reason to leave the front
				if (Height < Lowest - 3.0 && GetWorld()->LineTraceSingleByChannel(Under, Down.Location, Down.Location - Here.GetUnitAxis(EAxis::Z) * (Half.Z + 7.0), ECC_WorldStatic, Params))
				{
					Lowest = Height;
					Out = FTransform(Rot, Down.Location);
				}
			}
		}
	}
	return Lowest < High;
}

void ATuktuk::BringTo(const AActor* Box, TArray<ACaveOddity*>& Out)
{
	if (HasAuthority() && Box && FMath::Abs(Now_.Speed) <= 60.f && FVector::Dist2D(Box->GetActorLocation(), GetActorLocation()) <= Settings().DeliverRange)
	{
		TArray<ACaveOddity*> On;
		ACaveOddity::GoodsOn(this, On);
		Algo::Reverse(On); // the last one put on lies on top
		Out.Append(On);
	}
}

void ATuktuk::SetLoad(const TArray<FInventoryItemData>& InLoad)
{
	if (!HasAuthority())
	{
		return;
	}
	int32 Room = Settings().Capacity - CountLoad();
	for (const FInventoryItemData& Item : InLoad)
	{
		// One by one as long as there is room; the rest of it comes in one crate, so that nothing is lost
		int32 Left = ACaveOddity::IsGoods(Item) ? FMath::Max(1, Item.Quantity) : 0;
		while (Left > 0)
		{
			FInventoryItemData Part = Item;
			Part.Quantity = Room > 6 ? 1 : Left;
			ACaveOddity* Piece = ACaveOddity::PopGoods(GetWorld(), Part, GetActorTransform().TransformPosition(FVector(-96.0, 0.0, 220.0)), FVector::ZeroVector);
			if (!Piece)
			{
				break;
			}
			Left -= Part.Quantity;
			--Room;
			FTransform At;
			if (FindRoom(Piece->GetHalfSize(), Piece, At))
			{
				Piece->LayDown(At, Bed);
			}
		}
	}
}

void ATuktuk::DebugLoad(FName ItemId, int32 Count)
{
	FInventoryItemData Item;
	Item.ItemId = ItemId;
	Item.DisplayName = FText::FromName(ItemId);
	Item.QuotaValue = 1;
	Item.Quantity = Count;
	SetLoad({ Item });
}

// ---------------------------------------------------------------------------------------------------------------------
// Words
// ---------------------------------------------------------------------------------------------------------------------

ERYHandGesture ATuktuk::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Now_.Stand == ETuktukStand::Down ? ERYHandGesture::Push : ERYHandGesture::None;
}

ERYUse ATuktuk::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	const bool bBed = GetActorTransform().InverseTransformPosition(Hit.ImpactPoint).X < BedFrom;
	return bBed && Now_.Stand == ETuktukStand::Wheels ? ERYUse::Use : ERYUse::Ride; // the bed is no seat; one that lies on its side is heaved up
}

FText ATuktuk::GetInteractPrompt_Implementation() const
{
	const ACH_Prisoner* Me = LocalPrisoner(this);
	bool bBed = false;
	if (!LooksAtBed(Me, bBed))
	{
		return FText::GetEmpty();
	}
	if (Now_.Stand != ETuktukStand::Wheels)
	{
		return FMath::Abs(Now_.Tip) >= OnSide ? RYUseKeys::Line(ERYUse::Ride, TEXT("Tuktuku Kaldir")) : FText::GetEmpty();
	}
	if (bBed)
	{
		return FText::FromString(FString::Printf(TEXT("Kasa (%d / %d)"), CountLoad(), Settings().Capacity));
	}
	return InSeat(0) && InSeat(1) ? FText::FromString(TEXT("Koltuklar Dolu")) : RYUseKeys::Line(ERYUse::Ride, InSeat(0) ? TEXT("Yanina Otur") : TEXT("Tuktuku Sur"));
}

FText ATuktuk::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	const ATuktuk* Tuktuk = RiddenBy(Prisoner);
	if (!Tuktuk || FMath::Abs(Tuktuk->GetSpeed()) > 40.f)
	{
		return FText::GetEmpty(); // the middle of the view stays free on the way
	}
	return Tuktuk->IsDriver(Prisoner) ? RYUseKeys::Line(ERYUse::Use, TEXT("Korna   -   ") + RYUseKeys::Tag(ERYUse::Ride) + TEXT(" In")) : RYUseKeys::Line(ERYUse::Ride, TEXT("Tuktuktan In"));
}
