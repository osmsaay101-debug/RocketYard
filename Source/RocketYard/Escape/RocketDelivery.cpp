#include "Escape/RocketDelivery.h"

#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Escape/RocketCargo.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Sound/SoundWave.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketDelivery
{
	/** Server: seconds between nightfall and the helicopter in sight */
	constexpr double Delay = 6.0;
	/** It comes from the sea behind the volcano and leaves over it again, never over the prison */
	const FVector WayIn(-0.35, -0.94, 0.0), WayOut(-0.83, 0.56, 0.0);
	constexpr double Far = 26000.0;
	/** Free fall until the parachute is open */
	constexpr double Falls = 1.2;

	// SM_DropHeli_Body (Tools/Blender/build_rocket_delivery_g216.py): from the middle under the mast at the skids, nose +X
	const FVector MainHub(0.0, 0.0, 334.0), TailHub(-632.0, -30.0, 286.0), Hook(0.0, 0.0, 17.0), Lamp(249.0, 0.0, 21.0);
	constexpr double NetTop = 135.0;
	/** Where the canopy lies when it is down, from the pallet */
	const FTransform Fallen(FRotator(0.f, 38.f, 0.f), FVector(40.0, 215.0, 0.0));
	constexpr float FlareCandela = 26.f;
}

// ---------------------------------------------------------------------------------------------------------- the plan

FVector FRocketDropPlan::HeliAt(double T)
{
	using namespace RocketDelivery;
	const double Bob = 22.0 * FMath::Sin(T * 1.1) + 9.0 * FMath::Sin(T * 2.3);
	const FVector Sway(16.0 * FMath::Sin(T * 0.7), 14.0 * FMath::Sin(T * 0.9 + 1.0), Bob);
	if (T < Arrives)
	{
		const double Left = 1.0 - FMath::Max(0.0, T) / Arrives;
		return WayIn.GetSafeNormal() * (-Far * Left * Left) + FVector(0.0, 0.0, Hover + 2600.0 * FMath::SmoothStep(0.0, 1.0, Left)) + Sway * (1.0 - Left);
	}
	const double Away = FMath::Max(0.0, T - Releases - 1.0);
	return WayOut.GetSafeNormal() * (80.0 * Away * Away) + FVector(0.0, 0.0, Hover + 70.0 * Away) + Sway;
}

FRotator FRocketDropPlan::HeliTurn(double T)
{
	using namespace RocketDelivery;
	const double Turned = FMath::SmoothStep(Arrives - 0.5, Releases + 2.5, T);
	const FRotator Yaw(0.0, WayIn.Rotation().Yaw + FMath::FindDeltaAngleDegrees(WayIn.Rotation().Yaw, WayOut.Rotation().Yaw) * Turned, 0.0);
	// nose up while it brakes, down when it leaves
	const double Brakes = FMath::SmoothStep(1.0, 6.0, T) * (1.0 - FMath::SmoothStep(Arrives - 3.0, Arrives + 1.0, T));
	const double Leaves = FMath::SmoothStep(Releases + 1.0, Releases + 4.0, T);
	return FRotator(7.0 * Brakes - 13.0 * Leaves + 1.2 * FMath::Sin(T * 0.8), Yaw.Yaw, 1.5 * FMath::Sin(T * 1.3));
}

double FRocketDropPlan::LoadHeight(double T)
{
	const double From = Hover - Rope;
	if (T < Releases)
	{
		return HeliAt(T).Z - Rope;
	}
	const double Start = HeliAt(Releases).Z - Rope;
	const double Fall = T - Releases;
	if (T >= Lands)
	{
		return 0.0;
	}
	constexpr double G = 980.0, Slows = 0.4;
	const double Free = 0.5 * G * FMath::Square(RocketDelivery::Falls), Fast = G * RocketDelivery::Falls;
	if (Fall < RocketDelivery::Falls)
	{
		return Start - 0.5 * G * Fall * Fall;
	}
	// under the canopy it is as fast as it has to be to land in time
	const double Under = Fall - RocketDelivery::Falls, Whole = Lands - Releases - RocketDelivery::Falls;
	const double Settled = 1.0 - FMath::Exp(-Whole / Slows);
	const double Speed = (Start - Free - Fast * Slows * Settled) / (Whole - Slows * Settled);
	return FMath::Max(0.0, Start - Free - Speed * Under - (Fast - Speed) * Slows * (1.0 - FMath::Exp(-Under / Slows)));
}

double FRocketDropPlan::ChuteOpen(double T)
{
	return FMath::SmoothStep(Releases + RocketDelivery::Falls - 0.45, Releases + RocketDelivery::Falls + 0.35, T);
}

// ---------------------------------------------------------------------------------------------------------- the actor

ARocketDelivery::ARocketDelivery()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
	auto Model = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Rocket/Delivery/%s.%s"), Name, Name)).Object;
	};
	auto Mesh = [this](const TCHAR* Name, USceneComponent* Parent, UStaticMesh* Asset)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Parent);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Asset);
		C->SetCollisionProfileName(TEXT("NoCollision"));
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		return C;
	};
	auto Box = [this](const TCHAR* Name, const FVector& Middle, const FVector& Half)
	{
		UBoxComponent* C = CreateDefaultSubobject<UBoxComponent>(Name);
		C->SetupAttachment(RootComponent);
		C->SetMobility(EComponentMobility::Movable);
		C->SetRelativeLocation(Middle);
		C->SetBoxExtent(Half);
		C->SetCollisionProfileName(TEXT("BlockAll"));
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		return C;
	};
	LoadRoot = CreateDefaultSubobject<USceneComponent>(TEXT("LoadRoot"));
	LoadRoot->SetupAttachment(RootComponent);
	LoadRoot->SetMobility(EComponentMobility::Movable);
	Pallet = Mesh(TEXT("Pallet"), LoadRoot, Model(TEXT("SM_RocketDrop_Pallet")));
	Net = Mesh(TEXT("Net"), LoadRoot, Model(TEXT("SM_RocketDrop_Net")));
	Net->SetRelativeLocation(FVector(0.0, 0.0, 16.0));
	Chute = Mesh(TEXT("Chute"), LoadRoot, Model(TEXT("SM_RocketDrop_Chute")));
	Chute->SetRelativeLocation(FVector(0.0, 0.0, RocketDelivery::NetTop));
	Flare = Mesh(TEXT("Flare"), LoadRoot, Model(TEXT("SM_RocketDrop_Flare")));
	Flare->SetRelativeLocationAndRotation(FVector(76.0, 0.0, 17.0), FRotator(0.f, 78.f, 0.f));
	Flare->SetCastShadow(false);
	ChuteDown = Mesh(TEXT("ChuteDown"), RootComponent, Model(TEXT("SM_RocketDrop_ChuteDown")));
	ChuteDown->SetRelativeTransform(RocketDelivery::Fallen);
	ChuteDown->SetVisibility(false);
	PalletBox = Box(TEXT("PalletBox"), FVector(0.0, 0.0, 8.0), FVector(85.0, 85.0, 8.0));
	NetBox = Box(TEXT("NetBox"), FVector(0.0, 0.0, 66.0), FVector(80.0, 80.0, 50.0));

	FlareLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FlareLight"));
	FlareLight->SetupAttachment(Flare);
	FlareLight->SetMobility(EComponentMobility::Movable);
	FlareLight->SetRelativeLocation(FVector(14.0, 0.0, 14.0));
	FlareLight->SetIntensityUnits(ELightUnits::Candelas);
	FlareLight->SetIntensity(RocketDelivery::FlareCandela);
	FlareLight->SetAttenuationRadius(900.f);
	FlareLight->SetLightColor(FLinearColor(1.f, 0.13f, 0.06f));
	FlareLight->SetCastShadows(false);
	FlareLight->MaxDrawDistance = 9000.f;

	Heli = Mesh(TEXT("Heli"), RootComponent, Model(TEXT("SM_DropHeli_Body")));
	Rotor = Mesh(TEXT("Rotor"), Heli, Model(TEXT("SM_DropHeli_Rotor")));
	Rotor->SetRelativeLocation(RocketDelivery::MainHub);
	TailRotor = Mesh(TEXT("TailRotor"), Heli, Model(TEXT("SM_DropHeli_Tail")));
	TailRotor->SetRelativeLocation(RocketDelivery::TailHub);
	Rope = Mesh(TEXT("Rope"), Heli, ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")).Object);
	Rope->SetCastShadow(false);

	SearchLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("SearchLight"));
	SearchLight->SetupAttachment(Heli);
	SearchLight->SetMobility(EComponentMobility::Movable);
	SearchLight->SetRelativeLocation(RocketDelivery::Lamp);
	SearchLight->SetIntensityUnits(ELightUnits::Candelas);
	SearchLight->SetIntensity(70000.f);
	SearchLight->SetAttenuationRadius(8200.f);
	SearchLight->SetOuterConeAngle(9.f);
	SearchLight->SetInnerConeAngle(5.f);
	SearchLight->SetLightColor(FLinearColor(0.85f, 0.93f, 1.f));
	SearchLight->SetCastShadows(false);

	RotorSound = CreateDefaultSubobject<UAudioComponent>(TEXT("RotorSound"));
	RotorSound->SetupAttachment(Heli);
	RotorSound->SetSound(ConstructorHelpers::FObjectFinder<USoundWave>(TEXT("/Game/Audio/Environment/SFX_DropHeli_Loop.SFX_DropHeli_Loop")).Object);
	RotorSound->SetAutoActivate(false);
	RotorSound->bAllowSpatialization = true;
	RotorSound->bOverrideAttenuation = true;
	RotorSound->AttenuationOverrides.bAttenuate = true;
	RotorSound->AttenuationOverrides.bSpatialize = true;
	RotorSound->AttenuationOverrides.AttenuationShapeExtents = FVector(2500.0, 0.0, 0.0);
	RotorSound->AttenuationOverrides.FalloffDistance = 22000.f;
}

void ARocketDelivery::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARocketDelivery, Site);
	DOREPLIFETIME(ARocketDelivery, Parts);
	DOREPLIFETIME(ARocketDelivery, StartedAt);
	DOREPLIFETIME(ARocketDelivery, bOpened);
}

double ARocketDelivery::GetAge() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return (GS ? GS->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0) - StartedAt;
}

void ARocketDelivery::ServerSetup(ARocketSiteBase* InSite, const TArray<uint8>& InParts, bool bLiesThere)
{
	Site = InSite;
	Parts = InParts;
	StartedAt = 0.0;
	StartedAt = GetAge() + (bLiesThere ? -1000.0 : RocketDelivery::Delay);
	bCleared = bLiesThere;
}

void ARocketDelivery::BeginPlay()
{
	Super::BeginPlay();
	if (URYTactileFX::ShowsCosmetics(this))
	{
		URYTactileFX::Paint(Rope, FLinearColor(0.03f, 0.026f, 0.02f));
	}
	Show(0.f);
}

void ARocketDelivery::Debug_SetAge(float Seconds, bool bOpen)
{
	StartedAt += GetAge() - Seconds;
	bCleared |= Seconds > FRocketDropPlan::Lands;
	if (bOpen)
	{
		ServerOpen();
	}
	OnRep_Shown();
}

// ---------------------------------------------------------------------------------------------------------- server

void ARocketDelivery::ServerOpen()
{
	if (HasAuthority() && !bOpened && Site)
	{
		bOpened = true;
		Site->ServerUnpack(Parts);
		OnRep_Shown(); // the listen-server host gets no OnRep
		ForceNetUpdate();
	}
}

void ARocketDelivery::ClearGround()
{
	for (TActorIterator<ARocketCargo> It(GetWorld()); It; ++It)
	{
		if (!It->IsCarried() && FVector::Dist2D(It->GetActorLocation(), GetActorLocation()) < 135.0)
		{
			It->PutBeside();
		}
	}
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
		ACH_Prisoner* Who = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
		if (!Who || FMath::Abs(Who->GetActorLocation().Z - GetActorLocation().Z) > 260.0)
		{
			continue;
		}
		const FVector From = Who->GetActorLocation() - GetActorLocation();
		if (From.Size2D() < 135.0)
		{
			// Nobody is hurt in this game: he jumps aside
			const FVector Aside = From.GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
			for (const double Turn : { 0.0, 50.0, -50.0, 110.0, -110.0, 180.0 })
			{
				if (Who->TeleportTo(GetActorLocation() + Aside.RotateAngleAxis(Turn, FVector::UpVector) * 190.0 + FVector(0.0, 0.0, From.Z + 8.0), Who->GetActorRotation()))
				{
					break;
				}
			}
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Az kalsın yükün altında kalıyordun!")), ENotifySeverity::Warning);
		}
	}
}

void ARocketDelivery::Interact_Implementation(AController* Interactor)
{
	// Who: an awake prisoner on his feet. How far: Server_TryInteract's own trace. How often: it opens once
	const APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	const ACH_Prisoner* Who = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (HasAuthority() && Who && !Who->IsTased() && !Who->IsSeated() && !bOpened && GetAge() >= FRocketDropPlan::Lands)
	{
		ServerOpen();
	}
}

FText ARocketDelivery::GetInteractPrompt_Implementation() const
{
	return bOpened || GetAge() < FRocketDropPlan::Lands ? FText::GetEmpty() : FText::FromString(FString::Printf(TEXT("[E] Yükün ağını aç (%d parça)"), Parts.Num()));
}

// ---------------------------------------------------------------------------------------------------------- every machine

void ARocketDelivery::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Age = GetAge();
	if (HasAuthority() && !bCleared && Age >= FRocketDropPlan::Lands - 0.25)
	{
		bCleared = true;
		ClearGround();
	}
	Show(DeltaSeconds);
	if (bOpened && Age > FRocketDropPlan::Gone)
	{
		SetActorTickEnabled(false); // nothing moves any more
	}
}

void ARocketDelivery::Show(float DeltaSeconds)
{
	const double Age = GetAge();
	const bool bLanded = Age >= FRocketDropPlan::Lands, bFlies = Age >= 0.0 && Age < FRocketDropPlan::Gone;
	auto See = [](USceneComponent* C, bool bOn)
	{
		if (C->GetVisibleFlag() != bOn)
		{
			C->SetVisibility(bOn);
		}
	};
	auto Solid = [](UBoxComponent* C, bool bOn)
	{
		const ECollisionEnabled::Type Want = bOn ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
		if (C->GetCollisionEnabled() != Want)
		{
			C->SetCollisionEnabled(Want);
		}
	};
	Solid(PalletBox, bLanded);
	Solid(NetBox, bLanded && !bOpened);

	const bool bLoad = bFlies || bLanded;
	See(Pallet, bLoad);
	See(Net, bLoad && !bOpened);
	See(Flare, bLoad && !bOpened);
	See(FlareLight, bLoad && !bOpened);
	See(Heli, bFlies);
	See(Rotor, bFlies);
	See(TailRotor, bFlies);
	See(SearchLight, bFlies);
	See(ChuteDown, bLanded);
	const double Open = FRocketDropPlan::ChuteOpen(Age);
	See(Chute, !bLanded && bFlies && Open > 0.01);
	const bool bHangs = bFlies && Age < FRocketDropPlan::Releases;
	See(Rope, bHangs);

	// ---- the helicopter
	const FQuat Upright = GetActorQuat().Inverse(); // its way is the world's, not the pallet's
	const FVector HeliHere = FRocketDropPlan::HeliAt(Age);
	if (bFlies)
	{
		Heli->SetRelativeLocationAndRotation(Upright.RotateVector(HeliHere), Upright * FRocketDropPlan::HeliTurn(Age).Quaternion());
		Rotor->SetRelativeRotation(FRotator(0.0, FMath::Fmod(Age * 1650.0, 360.0), 0.0));
		TailRotor->SetRelativeRotation(FRotator(FMath::Fmod(Age * 2300.0, 360.0), 0.0, 0.0));
		// the lamp looks for the hole, then rests on it, then looks ahead again
		const FTransform Body = Heli->GetComponentTransform();
		const FVector From = Body.TransformPosition(RocketDelivery::Lamp);
		const FVector Below = GetActorLocation() + FVector(260.0 * FMath::Sin(Age * 0.9), 210.0 * FMath::Sin(Age * 1.3), 0.0);
		const FVector Ahead = From + Body.GetRotation().RotateVector(FVector(3000.0, 700.0 * FMath::Sin(Age * 0.8), -4200.0));
		const double OnHole = FMath::SmoothStep(FRocketDropPlan::Arrives - 5.0, FRocketDropPlan::Arrives - 1.0, Age) * (1.0 - FMath::SmoothStep(FRocketDropPlan::Lands - 9.0, FRocketDropPlan::Lands - 6.0, Age));
		SearchLight->SetWorldRotation((FMath::Lerp(Ahead, Below, OnHole) - From).Rotation());
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		if (bFlies)
		{
			const double Loud = FMath::SmoothStep(0.0, 4.0, Age) * (1.0 - FMath::SmoothStep(FRocketDropPlan::Gone - 5.0, FRocketDropPlan::Gone, Age));
			RotorSound->SetVolumeMultiplier(FMath::Max(0.01f, static_cast<float>(Loud)));
			if (!RotorSound->IsPlaying())
			{
				RotorSound->Play();
			}
		}
		else if (RotorSound->IsPlaying())
		{
			RotorSound->Stop();
		}
	}

	// ---- the load
	if (bLanded || !bFlies)
	{
		LoadRoot->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
	}
	else
	{
		// under the hook it lags behind; under the canopy it swings less and less. It lands where it has to
		const double Fallen = FMath::Clamp((Age - FRocketDropPlan::Releases) / (FRocketDropPlan::Lands - FRocketDropPlan::Releases), 0.0, 1.0);
		const FVector OnTheWay = FMath::Lerp(FVector(HeliHere.X, HeliHere.Y, 0.0), FVector::ZeroVector, FMath::SmoothStep(0.0, 0.8, Fallen));
		const FVector Hangs = bHangs ? FVector(HeliHere.X, HeliHere.Y, 0.0) : OnTheWay;
		const double Swing = bHangs ? 4.0 : 11.0 * FMath::Exp(-2.2 * Fallen) * (1.0 - FMath::SmoothStep(0.9, 1.0, Fallen));
		const FRotator Lean(Swing * FMath::Sin(Age * 1.9), Fallen * 200.0 * (1.0 - Fallen), Swing * FMath::Cos(Age * 1.6));
		LoadRoot->SetRelativeLocationAndRotation(Upright.RotateVector(Hangs) + FVector(0.0, 0.0, FRocketDropPlan::LoadHeight(Age)), Lean);
		Chute->SetRelativeScale3D(FVector(0.18 + 0.82 * Open, 0.18 + 0.82 * Open, 0.7 + 0.3 * Open) * (1.0 + 0.02 * FMath::Sin(Age * 7.0) * Open));
	}
	if (bHangs)
	{
		const FTransform Body = Heli->GetComponentTransform();
		const FVector A = Body.TransformPosition(RocketDelivery::Hook), B = LoadRoot->GetComponentTransform().TransformPosition(FVector(0.0, 0.0, RocketDelivery::NetTop));
		Rope->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(A - B).ToQuat(), (A + B) * 0.5, FVector(0.04, 0.04, FVector::Dist(A, B) / 100.0)));
	}
	if (FlareLight->GetVisibleFlag())
	{
		FlareLight->SetIntensity(RocketDelivery::FlareCandela * (0.82f + 0.18f * FMath::Sin(static_cast<float>(Age) * 23.f) * FMath::Sin(static_cast<float>(Age) * 7.7f)));
	}

	if (bLanded && bSawFall)
	{
		const FVector Here = GetActorLocation() + FVector(0.0, 0.0, 6.0);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Here, 1.f, 0.55f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Here, 0.6f, 0.6f);
		for (int32 i = 0; i < 6; ++i)
		{
			const FVector Way = FRotator(0.f, i * 60.f, 0.f).Vector();
			URYTactileFX::Puff(this, Here + Way * 95.0, (Way + FVector::UpVector * 0.4).GetSafeNormal(), FLinearColor(0.42f, 0.38f, 0.33f), 1.3f);
		}
	}
	bSawFall = !bLanded && bFlies;
}
