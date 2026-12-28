#include "WorkStations/Tuktuk.h"

#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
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
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/TuktukRules.h"
#include "WorkStations/TuktukShape.h"

using namespace TuktukShape;

namespace
{
	/** G-90: it rests on its side boards and the edge of the roof */
	constexpr float OnSide = 82.f;
	/** From here on the load slides off, and nobody holds on any more */
	constexpr float LoadGoes = 38.f, RidersGo = 48.f;
	constexpr float Gravity = 980.f;
	/** A frame that takes longer than this (seconds) moves it on by no more than this */
	constexpr float LongestStep = 0.16f;
	/** The box that must not run into anything: above kerbs and roots, below the roof. The open tailgate makes it longer */
	constexpr double HullNose = Nose - 4.0, HullTail = Tail + 2.0, HullSide = HalfWide - 2.0, HullLow = 54.0, HullHigh = 142.0;
	constexpr double GateLong = BoardTop - BedFloor;
	/** The tailgate falls open into its chains, and is swung shut by hand (degrees, seconds) */
	constexpr float GateWide = 90.f, GateFall = 640.f, GateLift = 230.f;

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
	Gate = Part(TEXT("Gate"), Mesh(TEXT("Gate")), Bed, HingeAt, true);
	Chain = Part(TEXT("Chain"), Mesh(TEXT("Chain")), Bed, ChainAt);
	Helm = Part(TEXT("Helm"), Mesh(TEXT("Helm")), RootScene, HelmAt);
	Helm->SetRelativeRotation(FRotationMatrix::MakeFromZX(HelmAxis, FVector::ForwardVector).ToQuat());
	Bar = Part(TEXT("Bar"), Mesh(TEXT("Steer")), RootScene, HeadAt);
	UStaticMesh* WheelMesh = Mesh(TEXT("Wheel"));
	Wheels.Add(Part(TEXT("WheelFront"), WheelMesh, Bar, FVector(FrontX, 0.0, WheelR) - HeadAt));
	Wheels.Add(Part(TEXT("WheelLeft"), WheelMesh, RootScene, FVector(RearX, -HalfTrack, WheelR)));
	Wheels.Add(Part(TEXT("WheelRight"), WheelMesh, RootScene, FVector(RearX, HalfTrack, WheelR)));

	static_assert(UE_ARRAY_COUNT(SeatAt) == NumSeats);
	for (int32 i = 0; i < NumSeats; ++i)
	{
		USceneComponent* C = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("Seat_%d"), i));
		C->SetupAttachment(RootScene);
		C->SetRelativeLocation(SeatAt[i]);
		Seats.Add(C);
	}

	HeadLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("HeadLight"));
	HeadLight->SetupAttachment(RootScene);
	HeadLight->SetRelativeLocationAndRotation(FVector(168.0, 0.0, 85.0), FRotator(-7.f, 0.f, 0.f));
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
	Sensor->SetRelativeLocation(FVector(14.0, 0.0, 110.0));
	Sensor->SetBoxExtent(FVector(66.0, 58.0, 50.0));
	Sensor->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Sensor->SetCollisionObjectType(ECC_Pawn);
	Sensor->SetCollisionResponseToAllChannels(ECR_Ignore);
	Sensor->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Overlap);
	Sensor->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Overlap);
	Sensor->SetGenerateOverlapEvents(true);
	Sensor->SetCanEverAffectNavigation(false);

	Engine = CreateDefaultSubobject<UAudioComponent>(TEXT("Engine"));
	Engine->SetupAttachment(RootScene);
	Engine->SetRelativeLocation(FVector(-60.0, 0.0, 42.0));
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
	DOREPLIFETIME(ATuktuk, bGateOpen);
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
	// G-135: on every machine, as the driver's own one works out the same way ahead of the server. G-174: every small plant, not one mesh
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		if (IsPlant(It->GetStaticMeshComponent()))
		{
			Plants.Add(It->GetStaticMeshComponent());
		}
	}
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
	Motion.Slip = Now_.Slip;
	Motion.Tip = Now_.Tip;
	Motion.Stand = Now_.Stand;
	Motion.Time = ServerTime();
	Motion.WishId = LastWishId;
	Motion.SinceWish = FMath::Min(WishHeld, 1.f);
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

int32 ATuktuk::SeatOf(const ACH_Prisoner* Prisoner) const
{
	return Prisoner && Prisoner->IsSeated() ? Seats.IndexOfByKey(Prisoner->GetSeat()) : INDEX_NONE;
}

int32 ATuktuk::FreeSeatNear(const FVector& Point) const
{
	const FVector At = GetActorTransform().InverseTransformPosition(Point);
	int32 Best = INDEX_NONE;
	double Near = BIG_NUMBER;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		// The hips, not the feet: that is what he sees of a seat
		const double Far = FVector::DistSquared2D(At, SeatAt[i] - FVector(26.0, 0.0, 0.0));
		if (Far < Near && !InSeat(i))
		{
			Near = Far;
			Best = i;
		}
	}
	return Best;
}

const USceneComponent* ATuktuk::GetHelm() const
{
	return Helm;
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

bool ATuktuk::LooksAt(const ACH_Prisoner* Who, FHitResult& Out) const
{
	if (!Who)
	{
		return false;
	}
	FVector Start, End;
	Who->GetInteractionTrace(Start, End);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukAim), false, Who);
	return GetWorld()->LineTraceSingleByChannel(Out, Start, End, ECC_Visibility, Params) && Out.GetActor() == this;
}

bool ATuktuk::IsBehindCab(const FVector& Point) const
{
	return GetActorTransform().InverseTransformPosition(Point).X < BedFrom;
}

ATuktuk* ATuktuk::GateInFront(const ACH_Prisoner* Who)
{
	if (!Who || Who->IsTased() || Who->IsGettingUp() || Who->IsSeated() || Who->IsAdminSpectating() || Who->GetHeldFloppingFish())
	{
		return nullptr;
	}
	// One hand is enough for the latch, so a log on the arm is no hindrance; the corn basket needs the same key itself
	const ACaveOddity* Held = ACaveOddity::CarriedBy(Who);
	if (Held ? Held->IsBasket() : Who->GetCarriedActor() != nullptr)
	{
		return nullptr;
	}
	FVector Start, End;
	Who->GetInteractionTrace(Start, End);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukGate), false, Who);
	if (Held)
	{
		Params.AddIgnoredActor(Held);
	}
	FHitResult Hit;
	if (!Who->GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		return nullptr;
	}
	ATuktuk* Tuktuk = Cast<ATuktuk>(Hit.GetActor());
	return Tuktuk && Hit.GetComponent() == Tuktuk->Gate && Tuktuk->Now_.Stand == ETuktukStand::Wheels && FMath::Abs(Tuktuk->Now_.Speed) < 60.f ? Tuktuk : nullptr;
}

void ATuktuk::UseGate(ACH_Prisoner* Who)
{
	// Who and how far: GateInFront, with the server's own trace from his eyes. How often: WasUsedNow.
	if (HasAuthority() && GateInFront(Who) == this && !WasUsedNow(Who->GetController()))
	{
		ToggleGate(Who);
	}
}

void ATuktuk::ToggleGate(ACH_Prisoner* Who)
{
	// Two who hold their keys down do not make it flutter; and it is shut and opened standing
	const double Time = GetWorld()->GetTimeSeconds();
	if (Time < NextGate || FMath::Abs(Now_.Speed) >= 60.f)
	{
		return;
	}
	NextGate = Time + 0.5;
	if (!bGateOpen)
	{
		// The same space that it must have to itself on the way (Blocked)
		FCollisionQueryParams Params = QueryParams();
		TArray<ACaveOddity*> On;
		ACaveOddity::GoodsOn(this, On);
		for (const ACaveOddity* Piece : On)
		{
			Params.AddIgnoredActor(Piece);
		}
		const FTransform At = GetActorTransform();
		const FVector Half(GateLong * 0.5 + 2.0, HullSide + 1.0, (HullHigh - HullLow) * 0.5 + 1.0);
		if (GetWorld()->OverlapBlockingTestByChannel(At.TransformPosition(FVector(HullTail - GateLong * 0.5, 0.0, (HullLow + HullHigh) * 0.5)), At.GetRotation(), ECC_Pawn, FCollisionShape::MakeBox(Half), Params))
		{
			Tell(Who, TEXT("Kapağın açılacağı yer yok, tuktuku biraz ileri al."), ENotifySeverity::Info);
			return;
		}
	}
	bGateOpen = !bGateOpen;
	ForceNetUpdate();
}

void ATuktuk::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller, with free hands. How far: the server's own trace. How often: WasUsedNow.
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	FHitResult Hit;
	if (!HasAuthority() || !HandsAreFree(Who) || !LooksAt(Who, Hit) || WasUsedNow(Interactor))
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
			Tell(Who, TEXT("Tuktuku kaldırdın. Virajda yavaşla!"), ENotifySeverity::Success);
		}
		return;
	}
	if (FMath::Abs(Now_.Speed) > 200.f)
	{
		return;
	}
	if (Hit.GetComponent() == Gate)
	{
		ToggleGate(Who);
		return;
	}
	if (IsBehindCab(Hit.ImpactPoint))
	{
		if (ACaveOddity* OnBack = ACaveOddity::OnBackOf(Who)) // G-198
		{
			if (!HasRoom() || !Stow(OnBack, IsInside(Hit.ImpactPoint) ? &Hit.ImpactPoint : nullptr))
			{
				Tell(Who, TEXT("Kasada buna yer yok."), ENotifySeverity::Warning);
			}
		}
		return; // the pieces on it are taken one by one
	}
	const int32 Seat = FreeSeatNear(Hit.ImpactPoint);
	if (Seat == INDEX_NONE)
	{
		Tell(Who, TEXT("Dört koltuk da dolu. Kasaya atlayabilirsin."), ENotifySeverity::Info);
		return;
	}
	TakenAt[Seat] = GetWorld()->GetTimeSeconds();
	Who->SitInSeat(Seats[Seat], Seat == 0 ? ERYSeatPose::Drive : Seat == 1 ? ERYSeatPose::RideFront : ERYSeatPose::RideBack);
	Who->GetToolsComponent()->Server_EquipToolSlot(0); // the hands are on the wheel, or hold on
	if (Seat == 0)
	{
		Wish = FVector2D::ZeroVector;
		WishAt = -100.0;
		Tell(Who, FString::Printf(TEXT("W gaz, S fren ve geri, A / D direksiyon. %s korna, %s iner."), *RYUseKeys::Tag(ERYUse::Use), *RYUseKeys::Tag(ERYUse::Ride)), ENotifySeverity::Info);
	}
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

void ATuktuk::LeaveKey(ACH_Prisoner* Rider)
{
	// Who and where: only somebody who sits in it. How often: a key pressed twice gets him in, not in and out again, and the other way round
	const int32 Seat = SeatOf(Rider);
	const double Time = GetWorld()->GetTimeSeconds();
	if (HasAuthority() && Seat != INDEX_NONE && Time - TakenAt[Seat] >= 0.35)
	{
		LastUse.Add(Rider->GetController(), Time);
		GetOff(Rider);
	}
}

void ATuktuk::GetOff(ACH_Prisoner* Rider)
{
	if (!HasAuthority() || RiddenBy(Rider) != this)
	{
		return;
	}
	const int32 Seat = FMath::Max(0, SeatOf(Rider));
	const bool bDriver = Seat == 0;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukOff), false, Rider);
	const FCollisionQueryParams Way = QueryParams();
	const FTransform Level(Now_.Rot, Now_.At); // without the lean of G-90
	const FVector Roof = Level.TransformPosition(FVector(20.0, 0.0, RoofTop + 98.0));
	FVector Best = Roof; // if it is walled in
	bool bFound = false;
	const auto HasRoomAt = [this, &Params](const FVector& Stand)
	{
		return !GetWorld()->OverlapBlockingTestByChannel(Stand, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(38.f, 86.f), Params);
	};
	const bool bFalling = Now_.Stand == ETuktukStand::Down;
	const double First = bFalling ? (Now_.Tip > 0.f ? 1.0 : -1.0) : FMath::Sign(SeatAt[Seat].Y); // never where it comes down
	// Beside his own seat, else beside the other row; four who fall out at once find four places
	const double Out = HalfWide + 50.0, Row = SeatAt[Seat].X - 8.0, Other = SeatAt[(Seat + 2) % NumSeats].X - 8.0;
	const FVector Spots[] = { FVector(Row, First * Out, 0.0), FVector(Other, First * Out, 0.0), FVector(Row, First * (Out + 85.0), 0.0), FVector(Other, First * (Out + 85.0), 0.0),
		FVector(Row, -First * Out, 0.0), FVector(Other, -First * Out, 0.0), FVector(Tail - (bGateOpen || GateAngle > 0.f ? GateLong : 0.0) - 55.0, 0.0, 0.0), FVector(Nose + 55.0, 0.0, 0.0) };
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
		FHitResult Wall;
		if (GetWorld()->LineTraceSingleByChannel(Wall, Level.TransformPosition(FVector(Spot.X, 0.0, 120.0)), Stand, ECC_Pawn, Way))
		{
			continue; // never to the other side of a wall
		}
		if (HasRoomAt(Stand))
		{
			Best = Stand;
			bFound = true;
			break;
		}
	}
	// G-112: something above the roof too: the nearest free ground around, behind a wall if it must be
	for (double Far = 200.0; !bFound && Far <= 900.0 && !HasRoomAt(Best); Far += 100.0)
	{
		for (int32 i = 0; i < 12; ++i)
		{
			const FVector Around = Level.TransformPosition(FRotator(0.0, i * 30.0, 0.0).RotateVector(FVector(Far, 0.0, 0.0)));
			FHitResult Ground;
			if (GetWorld()->LineTraceSingleByChannel(Ground, Around + FVector(0.0, 0.0, 250.0), Around - FVector(0.0, 0.0, 250.0), ECC_Pawn, Params)
				&& !Ground.bStartPenetrating && Ground.ImpactNormal.Z > 0.7 && HasRoomAt(Ground.ImpactPoint + FVector(0.0, 0.0, 96.0)))
			{
				Best = Ground.ImpactPoint + FVector(0.0, 0.0, 96.0);
				bFound = true;
				break;
			}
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
	bNewWish = true;
}

FCollisionQueryParams ATuktuk::QueryParams() const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukDrive), false, this);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It); // people and guards are pushed aside, not driven against
	}
	if (const ACaveHopper* Hopper = ACaveHopper::OnBedOf(this))
	{
		Params.AddIgnoredActor(Hopper); // G-265: it drives along
	}
	for (const TWeakObjectPtr<UPrimitiveComponent>& Plant : Plants)
	{
		if (Plant.IsValid())
		{
			Params.AddIgnoredComponent(Plant.Get());
		}
	}
	return Params;
}

bool ATuktuk::IsPlant(const UPrimitiveComponent* What)
{
	const UStaticMeshComponent* Mesh = Cast<UStaticMeshComponent>(What);
	return Mesh && Mesh->GetStaticMesh() && Mesh->IsCollisionEnabled() && Mesh->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block
		&& TuktukRules::GivesWay(Mesh->GetStaticMesh()->GetName(), Mesh->GetStaticMesh()->GetBoundingBox().GetSize() * Mesh->GetComponentScale().GetAbs());
}

bool ATuktuk::MeetsPlant(const FHitResult& Hit) const
{
	if (!IsPlant(Hit.GetComponent()))
	{
		return false;
	}
	Plants.AddUnique(Hit.GetComponent());
	return true;
}

bool ATuktuk::Blocked(const FVector& From, const FVector& To, const FQuat& Rot, FHitResult& Out) const
{
	const double Back = HullTail - (bGateOpen ? GateLong : 0.0);
	const FVector Up = Rot.RotateVector(FVector((HullNose + Back) * 0.5, 0.0, (HullLow + HullHigh) * 0.5));
	const FCollisionShape Hull = FCollisionShape::MakeBox(FVector((HullNose - Back) * 0.5, HullSide, (HullHigh - HullLow) * 0.5));
	bool bHit = GetWorld()->SweepSingleByChannel(Out, From + Up, To + Up, Rot, ECC_Pawn, Hull, QueryParams());
	for (int32 Try = 0; Try < 4 && bHit && MeetsPlant(Out); ++Try)
	{
		bHit = GetWorld()->SweepSingleByChannel(Out, From + Up, To + Up, Rot, ECC_Pawn, Hull, QueryParams());
	}
	return bHit;
}

void ATuktuk::Settle(FTuktukSim& S, float Dt, bool bAtOnce) const
{
	static const FVector Feet[3] = { FVector(FrontX, 0.0, 0.0), FVector(RearX, -HalfTrack, 0.0), FVector(RearX, HalfTrack, 0.0) };
	FCollisionQueryParams Params = QueryParams();
	FCollisionResponseParams NoPawns;
	NoPawns.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	FVector P[3];
	int32 Found = 0;
	for (int32 i = 0; i < 3; ++i)
	{
		P[i] = S.At + S.Rot.RotateVector(Feet[i]);
		FHitResult Hit;
		auto Below = [&]
		{
			return GetWorld()->LineTraceSingleByChannel(Hit, P[i] + FVector(0.0, 0.0, bAtOnce ? 200.0 : 62.0), P[i] - FVector(0.0, 0.0, bAtOnce ? 400.0 : 160.0), ECC_Pawn, Params, NoPawns);
		};
		bool bHit = Below();
		for (int32 Try = 0; Try < 4 && bHit && MeetsPlant(Hit); ++Try)
		{
			Params = QueryParams(); // the wheels do not climb it either
			bHit = Below();
		}
		if (bHit)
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
		Hit = FMath::Max(Hit, SubStep(S, Gas, Turn, bHandBrake, FMath::Min(Dt, LongestStep) / Parts));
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
	S.Steer = FMath::FInterpTo(S.Steer, Turn * FMath::Lerp(Set.SteerSlow, FMath::Lerp(Set.SteerFast, Set.SteerFastFull, Full), FMath::Sqrt(Fast)), Dt, 6.f);
	if (S.bGrounded)
	{
		// G-174: what the tyres do not hold of the bend's pull carries it outwards. The load presses them onto the ground
		const float Slide = TuktukRules::SlideOf(TuktukRules::PullOf(S.Speed, S.Steer, static_cast<float>(WheelBase)), FMath::Lerp(Set.GripEmpty, Set.GripFull, Full), Set.SlideGain, Set.SlideMax);
		S.Slip = FMath::FInterpTo(S.Slip, Slide, Dt, Set.SlideCatch);
	}

	float Bang = 0.f;
	if (FMath::Abs(S.Speed) > 0.5f)
	{
		// The rear axle runs where it points, the front wheel turns the rest round it
		const FVector Ahead = S.Rot.GetForwardVector();
		const float YawBy = FMath::RadiansToDegrees(S.Speed * Dt / static_cast<float>(WheelBase) * FMath::Tan(FMath::DegreesToRadians(S.Steer)));
		const FQuat NewRot = (FQuat(FVector::UpVector, FMath::DegreesToRadians(YawBy)) * S.Rot).GetNormalized();
		const FVector RearNow = S.At + Ahead * RearX + Ahead * (S.Speed * Dt) + S.Rot.GetRightVector() * (S.Slip * Dt);
		const FVector Goal = RearNow - NewRot.GetForwardVector() * RearX;
		FHitResult Hit;
		if (!Blocked(S.At, Goal, NewRot, Hit))
		{
			S.At = Goal;
			S.Rot = NewRot;
		}
		else
		{
			S.Slip = 0.f;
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
	float Pull = S.bGrounded ? TuktukRules::PullOf(S.Speed, S.Steer, static_cast<float>(WheelBase)) : 0.f;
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
			Tell(Rider, FString::Printf(TEXT("Çok sert döndün, tuktuk devrildi! %s ile kaldır."), *RYUseKeys::Tag(ERYUse::Ride)), ENotifySeverity::Danger);
		}
	}
	if (!bLanded && Far >= OnSide)
	{
		bLanded = true;
		Multicast_Bump(Now_.At + Now_.Rot.RotateVector(FVector(-60.0, Now_.Tip > 0.f ? -130.0 : 130.0, 20.0)), 1.f);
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
	WishHeld = (bNewWish ? 0.f : WishHeld) + FMath::Min(Dt, LongestStep);
	bNewWish = false;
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
	const double HitX = Now_.Speed < 0.f ? Tail : Nose; // the end it goes ahead with
	const float Bang = Step(Now_, Wish.Y, Wish.X, !Driver, Dt);
	ServerTip();
	if (Bang > 220.f)
	{
		Multicast_Bump(Now_.At + Now_.Rot.RotateVector(FVector(HitX, 0.0, 70.0)), FMath::Clamp(Bang / 800.f, 0.2f, 1.f));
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
		const double End = Sign > 0.0 ? Nose - 2.0 : (bGateOpen ? GateLong : 0.0) - Tail + 2.0;
		// Whoever sits in it or stands (or crouches) on the bed rides along
		const UActorComponent* Floor = Cast<UActorComponent>(It->GetMovementBaseObject());
		if (Floor && Floor->GetOwner() == this)
		{
			continue;
		}
		if ((Prisoner && (Prisoner->IsSeated() || Prisoner->IsAdminSpectating())) || Off.Z < -30.0 || Off.Z > 145.0 || Ahead < End - 90.0 || Ahead > End + 45.0 + Fast * 0.05 || FMath::Abs(Off.Y) > HalfWide + 28.0)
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
		Tell(Prisoner, TEXT("Tuktuk çarptı! Yoldan çekil."), ENotifySeverity::Danger);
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
			Tell(Rider, TEXT("Tuktuk denize düştü! Düştüğü yerin yakınına çekildi."), ENotifySeverity::Warning);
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
		Now_.Slip = Motion.Slip;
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
	const FVector Off = Motion.At - FMath::Lerp(A.At, B.At, T);
	const float YawOff = FRotator::NormalizeAxis(Motion.Rot.Yaw - (A.Yaw + FRotator::NormalizeAxis(B.Yaw - A.Yaw) * T));
	const float SpeedOff = Motion.Speed - FMath::Lerp(A.Speed, B.Speed, T);
	const bool bFar = Off.Size() > 250.0;
	OwedAt = bFar ? FVector::ZeroVector : Off;
	OwedYaw = bFar ? 0.f : YawOff;
	OwedSpeed = bFar ? 0.f : SpeedOff;
	if (bFar)
	{
		ShiftBy(Off, YawOff, SpeedOff);
	}
}

void ATuktuk::ShiftBy(const FVector& Off, float YawOff, float SpeedOff)
{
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
	const FVector2D Mine(FMath::Clamp(LocalWish.X, -1.0, 1.0), FMath::Clamp(LocalWish.Y, -1.0, 1.0));
	LocalWish = FVector2D::ZeroVector;
	if (!bWasDriving)
	{
		bWasDriving = true;
		Past.Reset();
		FMemory::Memzero(SentAt, sizeof(SentAt));
		WishId = Motion.WishId;
		Clock = 1.0; // 0 = never sent
		NextWish = 0.0;
		OwedAt = FVector::ZeroVector;
		OwedYaw = OwedSpeed = 0.f;
	}
	if (Clock >= NextWish)
	{
		NextWish = Clock + 1.0 / 30.0;
		SentAt[++WishId] = Clock;
		if (const ACH_Prisoner* Me = LocalPrisoner(this))
		{
			Me->GetInteractionComponent()->Server_TuktukWish(WishId, static_cast<float>(Mine.Y), static_cast<float>(Mine.X));
		}
	}
	Full = LoadShare();
	const float Part = 1.f - FMath::Exp(-3.f * Dt);
	ShiftBy(OwedAt * Part, OwedYaw * Part, OwedSpeed * Part);
	OwedAt *= 1.f - Part;
	OwedYaw *= 1.f - Part;
	OwedSpeed *= 1.f - Part;
	Step(Now_, static_cast<float>(Mine.Y), static_cast<float>(Mine.X), false, Dt);
	Clock += FMath::Min(Dt, LongestStep);
	Past.Add({ Clock, Now_.At, static_cast<float>(Now_.Rot.Rotator().Yaw), Now_.Speed });
	while (Past.Num() > 2 && Clock - Past[0].Time > 1.5)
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
	const FVector At = FVector(Motion.At) + FQuat(FVector::UpVector, YawBy * 0.5f).RotateVector(Was.GetForwardVector() * Motion.Speed + Was.GetRightVector() * Motion.Slip) * Late;
	const bool bJump = FVector::DistSquared(At, Now_.At) > FMath::Square(500.0);
	const float K = bJump ? 1.f : 1.f - FMath::Exp(-14.f * Dt);
	Now_.At = FMath::Lerp(Now_.At, At, K);
	Now_.Rot = FQuat::Slerp(Now_.Rot, Goal, K).GetNormalized();
	Now_.Speed = FMath::Lerp(Now_.Speed, Motion.Speed, K);
	Now_.Steer = FMath::Lerp(Now_.Steer, Motion.Steer, K);
	Now_.Slip = FMath::Lerp(Now_.Slip, Motion.Slip, K);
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
		ACH_Prisoner* Rider = InSeat(i);
		if (Follows[i] != Rider)
		{
			if (ACH_Prisoner* Left = Follows[i].Get(); Left && RiddenBy(Left) != this)
			{
				Left->RemoveTickPrerequisiteActor(this);
			}
			Follows[i] = Rider;
			if (Rider)
			{
				Rider->AddTickPrerequisiteActor(this); // he follows his seat after it has moved, not a frame later
			}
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
	ShowGate(Dt);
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
	Helm->SetRelativeRotation(FRotationMatrix::MakeFromZX(HelmAxis, FVector::ForwardVector).ToQuat() * FQuat(FVector::UpVector, FMath::DegreesToRadians(Now_.Steer * HelmRatio)));
	Rolled = FMath::Fmod(Rolled + FMath::RadiansToDegrees(Now_.Speed * Dt / static_cast<float>(WheelR)), 360.f);
	// The wheel's good side is its left one: the right wheel is turned round, so it rolls the other way in its own eyes
	Wheels[0]->SetRelativeRotation(FRotator(-Rolled, 0.f, 0.f));
	Wheels[1]->SetRelativeRotation(FRotator(-Rolled, 0.f, 0.f));
	Wheels[2]->SetRelativeRotation(FQuat(FVector::UpVector, UE_PI) * FRotator(Rolled, 0.f, 0.f).Quaternion());

	ShowRoad(At);

	const bool bDriven = InSeat(0) != nullptr;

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
			URYTactileFX::Burst(this, At.TransformPosition(FVector(-109.0, -76.0, 27.0)), -At.GetUnitAxis(EAxis::Y), FRYBurstParams::Smoke(FLinearColor(0.22f, 0.22f, 0.23f), 1));
		}
		if (bMine && Fast > 0.05f)
		{
			URYTactileFX::CameraTremor(const_cast<ACH_Prisoner*>(Me), 0.10f + 0.12f * Fast);
		}
	}
}

void ATuktuk::ShowRoad(const FTransform& At)
{
	const double Time = GetWorld()->GetTimeSeconds();
	if (FMath::Abs(Now_.Slip) > 30.f && Now_.bGrounded && Time >= NextSkid && URYTactileFX::ShowsCosmetics(this))
	{
		NextSkid = Time + 0.12;
		const float Hard = FMath::Clamp(FMath::Abs(Now_.Slip) / 110.f, 0.3f, 1.f);
		const FVector Out = At.GetUnitAxis(EAxis::Y) * FMath::Sign(Now_.Slip);
		for (const double Side : { -HalfTrack, HalfTrack })
		{
			URYTactileFX::Burst(this, At.TransformPosition(FVector(RearX, Side, 5.0)), (FVector::UpVector + Out * 0.8).GetSafeNormal(), FRYBurstParams::Dust(FLinearColor(0.42f, 0.35f, 0.25f), FMath::RoundToInt(1.f + 3.f * Hard)));
		}
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Hiss, At.TransformPosition(FVector(RearX, 0.0, 10.0)), 0.35f * Hard, FMath::FRandRange(0.5f, 0.6f));
	}
	if (FMath::Abs(Now_.Speed) > 60.f && Time >= NextRustle && URYTactileFX::ShowsCosmetics(this))
	{
		NextRustle = Time + 0.14;
		for (const TWeakObjectPtr<UPrimitiveComponent>& Plant : Plants)
		{
			if (!Plant.IsValid())
			{
				continue;
			}
			const FBoxSphereBounds Of = Plant->Bounds;
			const FVector In = At.InverseTransformPosition(Of.Origin);
			const double Wide = FMath::Min(Of.BoxExtent.X, Of.BoxExtent.Y) * 0.8;
			if (In.X < Tail - Wide || In.X > Nose + Wide || FMath::Abs(In.Y) > HalfWide + Wide || FMath::Abs(In.Z) > 250.0)
			{
				continue;
			}
			const FVector Leaves = At.TransformPosition(FVector(FMath::Clamp(In.X, Tail, Nose), FMath::Clamp(In.Y, -HalfWide, HalfWide), FMath::FRandRange(50.0, 110.0)));
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Leaves, 0.7f, FMath::FRandRange(0.8f, 1.05f));
			URYTactileFX::Burst(this, Leaves, FVector::UpVector, FRYBurstParams::Chips(FLinearColor(0.13f, 0.27f, 0.07f), 5));
			break;
		}
	}
}

void ATuktuk::ShowGate(float Dt)
{
	auto Turn = [this]()
	{
		Gate->SetRelativeRotation(FRotator(GateAngle, 0.f, 0.f));
		// The chain's end follows the ear of the tailgate, which runs on a circle about the hinge. It hangs, so it turns the other way
		Chain->SetRelativeRotation(FRotator(-ChainWide * GateAngle / GateWide, 0.f, 0.f));
	};
	if (!bGateShown)
	{
		bGateShown = true; // somebody who joins later finds it as it is
		bGateWasOpen = bGateOpen;
		GateAngle = bGateOpen ? GateWide : 0.f;
		Turn();
		return;
	}
	if (bGateWasOpen != bGateOpen)
	{
		bGateWasOpen = bGateOpen;
		GateSpeed = 0.f;
		GateKnocks = 0;
	}
	const bool bMoves = bGateOpen ? GateAngle < GateWide || GateSpeed != 0.f : GateAngle > 0.f;
	if (bMoves && !bGateSoft)
	{
		bGateSoft = true; // nobody is caught by it while it swings
		Gate->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	}
	else if (!bMoves && bGateSoft)
	{
		// Still, it is a wall or a step again, as soon as nobody stands in it
		const FTransform At = Gate->GetComponentTransform();
		FCollisionObjectQueryParams People(ECC_Pawn);
		FCollisionQueryParams NotMe(SCENE_QUERY_STAT(TuktukGateClear), false, this);
		if (!GetWorld()->OverlapAnyTestByObjectType(At.TransformPosition(FVector(0.0, 0.0, GateLong * 0.5)), At.GetRotation(), People, FCollisionShape::MakeBox(FVector(4.0, BedSide, GateLong * 0.5)), NotMe))
		{
			bGateSoft = false;
			Gate->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		}
	}
	if (!bMoves || Dt <= 0.f)
	{
		return;
	}
	Dt = FMath::Min(Dt, 0.05f);
	auto Knock = [this](ERYProcSfx Sound, float Volume, float Pitch)
	{
		if (URYTactileFX::ShowsCosmetics(this))
		{
			URYTactileFX::Sound(this, nullptr, Sound, Gate->GetComponentLocation(), Volume, Pitch);
		}
	};
	if (bGateOpen)
	{
		if (GateAngle <= 0.f)
		{
			Knock(ERYProcSfx::Click, 0.6f, 0.8f); // the latch
		}
		GateSpeed = GateSpeed == 0.f ? 70.f : GateSpeed + GateFall * FMath::Max(0.1f, FMath::Sin(FMath::DegreesToRadians(GateAngle))) * Dt;
		GateAngle += GateSpeed * Dt;
		if (GateAngle >= GateWide)
		{
			// The chains catch it, it springs back once or twice
			GateAngle = GateWide;
			Knock(ERYProcSfx::Thud, FMath::Clamp(GateSpeed / 300.f, 0.1f, 0.8f), 1.15f);
			GateSpeed = GateSpeed > 60.f && ++GateKnocks < 3 ? GateSpeed * -0.28f : 0.f;
		}
	}
	else
	{
		// Heaved up, then it falls against the posts
		GateSpeed = -GateLift * FMath::Lerp(1.25f, 0.6f, GateAngle / GateWide);
		GateAngle += GateSpeed * Dt;
		if (GateAngle <= 0.f)
		{
			GateAngle = GateSpeed = 0.f;
			Knock(ERYProcSfx::Thud, 0.5f, 1.35f);
			Knock(ERYProcSfx::Click, 0.6f, 0.75f);
		}
	}
	Turn();
}

void ATuktuk::Multicast_Horn_Implementation()
{
	if (HornSound && GetNetMode() != NM_DedicatedServer)
	{
		UGameplayStatics::PlaySoundAtLocation(this, HornSound, GetActorTransform().TransformPosition(FVector(Nose - 20.0, 0.0, 90.0)), 0.9f, FMath::FRandRange(0.97f, 1.03f), 0.f, FarSound);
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
// Words
// ---------------------------------------------------------------------------------------------------------------------

ERYHandGesture ATuktuk::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Now_.Stand == ETuktukStand::Down || Hit.GetComponent() == Gate ? ERYHandGesture::Push : ERYHandGesture::None;
}

ERYUse ATuktuk::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	// The bed is no seat; the tailgate has the key of the tuktuk, because [E] loads over it; one that lies on its side is heaved up
	return IsBehindCab(Hit.ImpactPoint) && Hit.GetComponent() != Gate && Now_.Stand == ETuktukStand::Wheels ? ERYUse::Use : ERYUse::Ride;
}

FText ATuktuk::GetInteractPrompt_Implementation() const
{
	const ACH_Prisoner* Me = LocalPrisoner(this);
	FHitResult Hit;
	if (!LooksAt(Me, Hit))
	{
		return FText::GetEmpty();
	}
	if (Now_.Stand != ETuktukStand::Wheels)
	{
		return FMath::Abs(Now_.Tip) >= OnSide ? RYUseKeys::Line(ERYUse::Ride, TEXT("TUKTUKU KALDIR")) : FText::GetEmpty();
	}
	// In capitals here already: the HUD's own ToUpper knows only A..Z
	if (Hit.GetComponent() == Gate)
	{
		return RYUseKeys::Line(ERYUse::Ride, bGateOpen ? TEXT("KAPAĞI KAPAT") : TEXT("KAPAĞI AÇ"));
	}
	if (IsBehindCab(Hit.ImpactPoint))
	{
		if (const ACaveOddity* OnBack = HasRoom() ? ACaveOddity::OnBackOf(Me) : nullptr) // G-198
		{
			return RYUseKeys::Line(ERYUse::Use, FString::Printf(TEXT("KASAYA KOY: %s   (%d/%d)"), *ACaveOddity::Upper(OnBack->GetFindName()), CountLoad(), Settings().Capacity));
		}
		return ACaveHopper::OnBedOf(this) ? INVTEXT("VAGONUN HAZNESİ YÜKLÜ") : FText::FromString(FString::Printf(TEXT("KASA (%d / %d)"), CountLoad(), Settings().Capacity));
	}
	const int32 Seat = FreeSeatNear(Hit.ImpactPoint);
	return Seat == INDEX_NONE ? FText::FromString(TEXT("KOLTUKLAR DOLU"))
		: RYUseKeys::Line(ERYUse::Ride, Seat == 0 ? TEXT("DİREKSİYONA GEÇ") : Seat == 1 ? TEXT("ÖNE OTUR") : TEXT("ARKAYA OTUR"));
}

FString ATuktuk::GateHint(const ACH_Prisoner* Who)
{
	const ATuktuk* Tuktuk = GateInFront(Who);
	return Tuktuk ? TEXT("   ") + RYUseKeys::Tag(ERYUse::Ride) + (Tuktuk->bGateOpen ? TEXT(" KAPAĞI KAPAT") : TEXT(" KAPAĞI AÇ")) : FString();
}

FText ATuktuk::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	const ATuktuk* Tuktuk = RiddenBy(Prisoner);
	if (!Tuktuk || FMath::Abs(Tuktuk->GetSpeed()) > 40.f)
	{
		return FText::GetEmpty(); // the middle of the view stays free on the way
	}
	return Tuktuk->IsDriver(Prisoner) ? RYUseKeys::Line(ERYUse::Use, TEXT("KORNA   -   ") + RYUseKeys::Tag(ERYUse::Ride) + TEXT(" İN")) : RYUseKeys::Line(ERYUse::Ride, TEXT("TUKTUKTAN İN"));
}
