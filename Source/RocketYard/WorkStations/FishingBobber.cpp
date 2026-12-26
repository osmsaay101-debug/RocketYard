#include "WorkStations/FishingBobber.h"
#include "WorkStations/SeaShark.h"
#include "Player/COMP_SeaJunk.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "EngineUtils.h"
#include "Engine/NetConnection.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/PlayerState.h"
#include "Tactile/RYTactileFX.h"

AFishingBobber::AFishingBobber()
{
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(30.f);
	PrimaryActorTick.bCanEverTick = true;

	BobberRoot = CreateDefaultSubobject<USceneComponent>(TEXT("BobberRoot"));
	SetRootComponent(BobberRoot);

	BobberTopMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BobberTopMesh"));
	BobberTopMesh->SetupAttachment(BobberRoot);
	BobberTopMesh->SetRelativeLocation(FVector(0.f, 0.f, 4.5f));
	BobberTopMesh->SetRelativeScale3D(FVector(0.16f, 0.16f, 0.14f));
	BobberTopMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BobberTopMesh->SetCastShadow(false);

	BobberBottomMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BobberBottomMesh"));
	BobberBottomMesh->SetupAttachment(BobberRoot);
	BobberBottomMesh->SetRelativeLocation(FVector(0.f, 0.f, -3.5f));
	BobberBottomMesh->SetRelativeScale3D(FVector(0.14f, 0.14f, 0.13f));
	BobberBottomMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BobberBottomMesh->SetCastShadow(false);

	SplashRingMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SplashRingMesh"));
	SplashRingMesh->SetupAttachment(BobberRoot);
	SplashRingMesh->SetRelativeLocation(FVector(0.f, 0.f, 0.f));
	SplashRingMesh->SetRelativeScale3D(FVector(0.35f, 0.35f, 0.015f));
	SplashRingMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SplashRingMesh->SetCastShadow(false);
	SplashRingMesh->SetVisibility(false);

	FishingLineMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FishingLineMesh"));
	FishingLineMesh->SetupAttachment(BobberRoot);
	FishingLineMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FishingLineMesh->SetCastShadow(false);

	HookedCatchMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HookedCatchMesh"));
	HookedCatchMesh->SetupAttachment(BobberRoot);
	HookedCatchMesh->SetRelativeLocation(FVector(0.f, 0.f, -18.f));
	HookedCatchMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	HookedCatchMesh->SetVisibility(false);

	ShoreTouch = CreateDefaultSubobject<USphereComponent>(TEXT("ShoreTouch"));
	ShoreTouch->SetupAttachment(BobberRoot);
	ShoreTouch->InitSphereRadius(45.f);
	ShoreTouch->SetCollisionResponseToAllChannels(ECR_Ignore);
	ShoreTouch->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	ShoreTouch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ShoreTouch->SetGenerateOverlapEvents(false);
	ShoreTouch->SetCanEverAffectNavigation(false);
	ShoreTouch->CanCharacterStepUpOn = ECB_No;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (SphereFinder.Succeeded())
	{
		BobberTopMesh->SetStaticMesh(SphereFinder.Object);
		BobberBottomMesh->SetStaticMesh(SphereFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (CylFinder.Succeeded())
	{
		SplashRingMesh->SetStaticMesh(CylFinder.Object);
		FishingLineMesh->SetStaticMesh(CylFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BasicMatFinder(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (BasicMatFinder.Succeeded())
	{
		BobberTopMesh->SetMaterial(0, BasicMatFinder.Object);
		BobberBottomMesh->SetMaterial(0, BasicMatFinder.Object);
		SplashRingMesh->SetMaterial(0, BasicMatFinder.Object);
		FishingLineMesh->SetMaterial(0, BasicMatFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> SplashSfx(TEXT("/Game/Audio/Environment/SC_Fish_Splash.SC_Fish_Splash"));
	if (SplashSfx.Succeeded()) { SplashSound = SplashSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> BiteSfx(TEXT("/Game/Audio/Environment/SFX_Fish_Bite.SFX_Fish_Bite"));
	if (BiteSfx.Succeeded()) { BiteSound = BiteSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> CatchSfx(TEXT("/Game/Audio/Environment/SFX_Fish_Catch.SFX_Fish_Catch"));
	if (CatchSfx.Succeeded()) { CatchSound = CatchSfx.Object; }
}

void AFishingBobber::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFishingBobber, CasterPrisoner);
	DOREPLIFETIME(AFishingBobber, BobberState);
	DOREPLIFETIME(AFishingBobber, RolledCatchType);
	DOREPLIFETIME(AFishingBobber, MoreCatches);
	DOREPLIFETIME(AFishingBobber, RolledKg);
	DOREPLIFETIME(AFishingBobber, MoreKg);
	DOREPLIFETIME(AFishingBobber, Nibble);
	// G-158: where the fight stands. Every machine runs its rules along and is put right by this
	DOREPLIFETIME(AFishingBobber, FightState);
	DOREPLIFETIME(AFishingBobber, HookSpot);
	DOREPLIFETIME(AFishingBobber, ShorePlace);
	DOREPLIFETIME_CONDITION(AFishingBobber, bIsReelHeld, COND_SkipOwner);
}

void AFishingBobber::BeginPlay()
{
	Super::BeginPlay();

	if (BobberTopMesh)
	{
		if (UMaterialInstanceDynamic* RedMID = BobberTopMesh->CreateAndSetMaterialInstanceDynamic(0))
		{
			RedMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.82f, 0.16f, 0.14f, 1.f));
		}
	}
	if (BobberBottomMesh)
	{
		if (UMaterialInstanceDynamic* WhiteMID = BobberBottomMesh->CreateAndSetMaterialInstanceDynamic(0))
		{
			WhiteMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.94f, 0.91f, 0.84f, 1.f));
		}
	}
	if (SplashRingMesh)
	{
		if (UMaterialInstanceDynamic* FoamMID = SplashRingMesh->CreateAndSetMaterialInstanceDynamic(0))
		{
			FoamMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.88f, 0.96f, 1.0f, 1.f));
		}
	}
	if (FishingLineMesh && LineSegmentMesh)
	{
		// G-15: an art line piece replaces the stand-in on every piece, the first one too, with its own material
		FishingLineMesh->SetStaticMesh(LineSegmentMesh);
		FishingLineMesh->EmptyOverrideMaterials();
	}
	else if (FishingLineMesh)
	{
		LineInk = FishingLineMesh->CreateAndSetMaterialInstanceDynamic(0); // G-158: pale to red with the tension, one for every piece
	}

	RefreshHookedCatchVisual();
	RefreshShoreTouch();
}

void AFishingBobber::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// However it goes (destroyed, the level ends, the caster left), the caster never keeps a dead bobber
	if (HasAuthority() && IsValid(CasterPrisoner))
	{
		CasterPrisoner->ClearActiveBobber(this);
	}
	Super::EndPlay(EndPlayReason);
}

// =====================================================================================================================
// The rod
// =====================================================================================================================

int32 AFishingBobber::GetRodLevel() const
{
	return CasterPrisoner ? CasterPrisoner->GetToolLevel(UCOMP_PrisonerTools::Rod) : 1;
}

float AFishingBobber::GetBandHalfAt(int32 RodLevel)
{
	return FMath::Clamp(GetDefault<AFishingBobber>()->FirstBandHalf + UCOMP_PrisonerTools::GetReelBandMore(RodLevel), 0.05f, 0.45f);
}

float AFishingBobber::GetRareChanceAt(int32 RodLevel)
{
	return FMath::Clamp(GetDefault<AFishingBobber>()->FirstRareChance + UCOMP_PrisonerTools::GetRareMore(RodLevel), 0.f, 1.f);
}

FFishRod AFishingBobber::RodAt(int32 RodLevel)
{
	FFishRod Rod;
	Rod.Reel = FMath::Max(0.1f, UCOMP_PrisonerTools::GetReelPace(RodLevel));
	Rod.Angle = GetBandHalfAt(RodLevel) / FMath::Max(0.05f, GetDefault<AFishingBobber>()->FirstBandHalf);
	Rod.Line = 1.f + 3.f * UCOMP_PrisonerTools::GetReelBandMore(RodLevel); // half as much again with the best rod
	return Rod;
}

ESeaCatchType AFishingBobber::CatchForRoll(float Roll, int32 RodLevel)
{
	// G-163: the rare ones first (more with a better rod), a fifth of the rest is junk, everything else a common fish (DT_SeaCatch)
	const float Rare = GetRareChanceAt(RodLevel);
	if (Roll < Rare)
	{
		return FRYSeaCatch::Pick(ESeaTier::Rare, Roll / Rare);
	}
	const float Junk = GetDefault<AFishingBobber>()->JunkShare;
	const float Rest = (Roll - Rare) / FMath::Max(1.f - Rare, KINDA_SMALL_NUMBER);
	return Rest < Junk ? FRYSeaCatch::Pick(ESeaTier::Junk, Rest / Junk) : FRYSeaCatch::Pick(ESeaTier::Common, (Rest - Junk) / FMath::Max(1.f - Junk, KINDA_SMALL_NUMBER));
}

// =====================================================================================================================
// Who is where, and how long the wire is
// =====================================================================================================================

bool AFishingBobber::IsCasterLocalHere() const
{
	return CasterPrisoner && CasterPrisoner->IsLocallyControlled();
}

float AFishingBobber::GetRoundTrip() const
{
	if (!CasterPrisoner || (HasAuthority() && IsCasterLocalHere()))
	{
		return 0.f;
	}
	float Rtt = 0.f;
	if (const APlayerController* PC = Cast<APlayerController>(CasterPrisoner->GetController()))
	{
		if (const UNetConnection* Conn = PC->GetNetConnection())
		{
			Rtt = Conn->AvgLag;
		}
	}
	if (Rtt <= 0.f)
	{
		if (const APlayerState* PS = CasterPrisoner->GetPlayerState())
		{
			Rtt = PS->GetPingInMilliseconds() / 1000.f;
		}
	}
	return FMath::Clamp(Rtt, 0.f, 0.6f); // whatever the connection claims
}

float AFishingBobber::GetRemoteAllowance() const
{
	return !CasterPrisoner || IsCasterLocalHere() ? 0.f : GetRoundTrip() + 0.1f;
}

float AFishingBobber::GetAnswerLag() const
{
	// The round trip and the wait for the next update. The host's own prisoner has none, and nobody else's hands are judged here
	if (!CasterPrisoner || HasAuthority() == IsCasterLocalHere())
	{
		return 0.f;
	}
	return FMath::Min(GetRoundTrip(), 0.5f) + 0.03f;
}

void AFishingBobber::Tell(ACH_Prisoner* Who, const FString& Message, bool bGood) const
{
	if (APC_PrisonerController* PC = IsValid(Who) ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Message), bGood ? ENotifySeverity::Success : ENotifySeverity::Warning);
	}
}

// =====================================================================================================================
// Server: the cast, the wait, the bite
// =====================================================================================================================

void AFishingBobber::LaunchFromCaster(ACH_Prisoner* InCaster, const FVector& InitialVelocity)
{
	CasterPrisoner = InCaster;
	Velocity = InitialVelocity;
	BobberState = EFishingBobberState::Flying;
	StateTimer = 0.f;
	LastHandTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
}

void AFishingBobber::TickServer(float DeltaTime)
{
	if (!IsValid(CasterPrisoner) || !CasterPrisoner->GetController() || CasterPrisoner->IsTased())
	{
		Destroy(); // EndPlay takes it from the caster
		return;
	}
	if (FVector::Dist(CasterPrisoner->GetActorLocation(), GetActorLocation()) > FarthestLine)
	{
		Tell(CasterPrisoner, TEXT("Çok uzaklaştın, misina yetmedi."));
		Destroy();
		return;
	}

	// G-158: no life span; every state has its own clock
	StateTimer += DeltaTime;
	switch (BobberState)
	{
	case EFishingBobberState::Flying:
		TickFlight(DeltaTime);
		break;
	case EFishingBobberState::Floating:
		TickWait();
		break;
	case EFishingBobberState::Biting:
		if (GetWorld()->GetTimeSeconds() - BiteStartTime > BiteWindowSeconds + GetRemoteAllowance())
		{
			ServerFishTookBait();
		}
		break;
	case EFishingBobberState::Reeling:
	case EFishingBobberState::AtShore:
		TickFight(DeltaTime);
		break;
	case EFishingBobberState::LandedOnGround:
		if (StateTimer >= 1.25f)
		{
			Destroy();
		}
		break;
	}
}

void AFishingBobber::TickFlight(float DeltaTime)
{
	if (StateTimer > 8.f)
	{
		Destroy(); // it fell past everything
		return;
	}
	const FVector PrevLoc = GetActorLocation();
	Velocity.Z -= 980.f * DeltaTime;
	const FVector NextLoc = PrevLoc + Velocity * DeltaTime;

	// Co-op Teammate Hook Yank
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Target = *It;
		if (!Target || Target == CasterPrisoner)
		{
			continue;
		}
		const FVector TargetCenter = Target->GetActorLocation() + FVector(0.f, 0.f, 30.f);
		if (FVector::Dist(NextLoc, TargetCenter) <= 78.f)
		{
			FVector PullDir = (CasterPrisoner->GetActorLocation() - Target->GetActorLocation());
			PullDir.Z = 0.f;
			Target->LaunchCharacter(PullDir.GetSafeNormal() * 520.f + FVector(0.f, 0.f, 250.f), true, true);
			Multicast_PlayFishingSFX(2, TargetCenter);
			ServerFinishSoon();
			return;
		}
	}

	// Sea water hit (only real sea water volumes: the mine and the cave below sea level are dry)
	float HitSurfaceZ = 0.f;
	if (USeaWaterLibrary::GetWaterSurfaceAt(this, NextLoc, HitSurfaceZ) && NextLoc.Z <= HitSurfaceZ && PrevLoc.Z >= HitSurfaceZ - 60.f)
	{
		WaterSurfaceZ = HitSurfaceZ;
		SetActorLocation(FVector(NextLoc.X, NextLoc.Y, WaterSurfaceZ));
		Velocity = FVector::ZeroVector;
		BobberState = EFishingBobberState::Floating;
		StartWait();
		Multicast_PlayFishingSFX(0, GetActorLocation());
		return;
	}

	// Solid ground hit
	FHitResult Hit;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);
	Params.AddIgnoredActor(CasterPrisoner);
	if (GetWorld()->LineTraceSingleByChannel(Hit, PrevLoc, NextLoc, ECC_Visibility, Params))
	{
		SetActorLocation(Hit.ImpactPoint + FVector(0.f, 0.f, 6.f));
		Velocity = FVector::ZeroVector;
		BobberState = EFishingBobberState::LandedOnGround;
		StateTimer = 0.f;
		return;
	}

	SetActorLocation(NextLoc);
}

void AFishingBobber::StartWait()
{
	// Nobody is told before it bites
	NextCatch = CatchForRoll(FMath::FRand(), GetRodLevel());
	FRandomStream Dice(FMath::Rand());
	BitePlan.Roll(FFishFightRow::For(static_cast<int32>(NextCatch)), Dice);
	StateTimer = 0.f;
	Nibble = 0;
}

void AFishingBobber::TickWait()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now - LastHandTime > ForgottenSeconds)
	{
		Tell(CasterPrisoner, TEXT("Olta sahipsiz kaldı, misina toplandı."));
		Destroy();
		return;
	}
	const uint8 Nibbles = static_cast<uint8>(BitePlan.NibbleOn(StateTimer));
	if (Nibbles != Nibble)
	{
		Nibble = Nibbles;
		OnRep_Nibble();
	}
	if (StateTimer < BitePlan.BiteAt)
	{
		return;
	}

	// F4-06: the fish bites; the angler has BiteWindowSeconds to press the reel
	RolledCatchType = ForcedCatchType >= 0 ? static_cast<ESeaCatchType>(FMath::Clamp(ForcedCatchType, 0, static_cast<int32>(ESeaCatchType::Count) - 1)) : NextCatch;
	RolledKg = FRYSeaCatch::RollKg(RolledCatchType);
	Nibble = 0;
	HookSpot = GetActorLocation();
	ShorePlace = FindShorePlace();
	BiteStartTime = Now;
	bIsReelHeld = false;
	BobberState = EFishingBobberState::Biting;
	StateTimer = 0.f;
	RefreshHookedCatchVisual();
	Multicast_PlayFishingSFX(1, HookSpot);
}

void AFishingBobber::ServerFishTookBait()
{
	Tell(CasterPrisoner, TEXT("Kaçırdın! Balık yemi kapıp gitti, bekle..."));
	Multicast_PlayFishingSFX(0, GetActorLocation());
	BobberState = EFishingBobberState::Floating;
	BiteLostTime = GetWorld()->GetTimeSeconds();
	bIsReelHeld = false;
	StartWait();
	RefreshHookedCatchVisual();
}

void AFishingBobber::HandleReelInput()
{
	if (!HasAuthority() || bServerFinished || !GetWorld())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	LastHandTime = Now;
	switch (BobberState)
	{
	case EFishingBobberState::Reeling:
	case EFishingBobberState::AtShore:
		bIsReelHeld = true;
		return;
	case EFishingBobberState::Biting:
		// Clicked as the fish bit, before this player's screen showed it
		ServerTryStartReeling(!IsCasterLocalHere(), 0.f);
		return;
	case EFishingBobberState::Floating:
		if (Now - BiteLostTime < 0.4 + GetRemoteAllowance())
		{
			return; // a strike a moment too late: he did not mean to take the line in
		}
		if (BitePlan.NibbleOn(StateTimer, 0.1f + GetRemoteAllowance()) > 0)
		{
			// G-158: struck at a nibble
			Tell(CasterPrisoner, TEXT("Daha ısırmamıştı! Balık ürktü, derin batışı bekle."));
			Multicast_PlayFishingSFX(0, GetActorLocation());
			StartWait();
			return;
		}
		break;
	default:
		break;
	}
	Destroy(); // takes the line in
}

void AFishingBobber::SetReelHeld(bool bHeld)
{
	if (!HasAuthority() || bServerFinished)
	{
		return;
	}
	if (BobberState == EFishingBobberState::Biting)
	{
		// The host's own prisoner reacts here; a remote client reacts through Server_ReactToBite
		if (bHeld && IsCasterLocalHere())
		{
			ServerTryStartReeling(false, 0.f);
		}
		return;
	}
	bIsReelHeld = bHeld;
}

void AFishingBobber::Server_ReactToBite_Implementation(float ClientReactionSeconds)
{
	// Who: only the caster's own connection can call this (the bobber is owned by its prisoner).
	// How far / how often: one reaction per bite; it only counts while the server is in the bite.
	// The reaction time it claims can only make it miss: the window is timed on the server clock (plus the round trip).
	if (!IsValid(CasterPrisoner) || CasterPrisoner->IsTased() || bServerFinished)
	{
		return;
	}
	ServerTryStartReeling(true, ClientReactionSeconds);
}

void AFishingBobber::ServerTryStartReeling(bool bFromRemote, float ClientReactionSeconds)
{
	if (!HasAuthority() || BobberState != EFishingBobberState::Biting || !GetWorld())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	LastHandTime = Now;
	// The client says how long it took after it saw the bite; the server only lets that cover the round trip
	bool bInTime = Now - BiteStartTime <= BiteWindowSeconds + (bFromRemote ? GetRemoteAllowance() : 0.f);
	if (bFromRemote && !(ClientReactionSeconds >= 0.f && ClientReactionSeconds <= BiteWindowSeconds + 0.02f))
	{
		bInTime = false;
	}
	if (!bInTime)
	{
		ServerFishTookBait();
		return;
	}

	bIsReelHeld = true;
	BobberState = EFishingBobberState::Reeling;
	StateTimer = 0.f;
	ShorePlace = FindShorePlace();
	ShoreLookTime = Now;
	Fight.Start(FFishFightRow::For(static_cast<int32>(RolledCatchType)), RodAt(GetRodLevel()), FMath::Rand());
	bFightOn = true;
	if (ForcedPullUntil > Now)
	{
		Fight.Force(ForcedRun, static_cast<float>(ForcedPullUntil - Now));
	}
	FightState = Fight.GetState();
	ShowFight();
	ServerCounter = ServerMaxTension = 0.f;
	ServerRollMoreBites();
	RefreshHookedCatchVisual();
}

void AFishingBobber::Server_ReportReel_Implementation(float InSpeed, float InProgress, float InDanger, bool bHeld)
{
	// G-158. Who: only the caster's connection (owner). How far, how often: any, it changes nothing: the server reels by itself
	if (BobberState == EFishingBobberState::Reeling && !IsCasterLocalHere() && !(InProgress <= Fight.GetProgress() + 0.15f))
	{
		++ClampedReelReports;
	}
}

// =====================================================================================================================
// Server: the fight and its ends
// =====================================================================================================================

FVector AFishingBobber::FindShorePlace() const
{
	const FVector Me = CasterPrisoner->GetActorLocation();
	FVector Out = (FVector(HookSpot) - Me).GetSafeNormal2D();
	if (Out.IsNearlyZero())
	{
		Out = CasterPrisoner->GetActorForwardVector().GetSafeNormal2D();
	}
	const float Feet = Me.Z - CasterPrisoner->GetSimpleCollisionHalfHeight();
	FVector Place = Me + Out * 95.f;
	Place.Z = FMath::Max(WaterSurfaceZ, Feet - 60.f); // from a high pier it hangs on the line just below the planks
	Place.Z = FMath::Max(Place.Z, GroundAt(GetWorld(), Place, Feet + 120.0) + 6.0); // G-166: the beach may rise before him
	return Place;
}

double AFishingBobber::GroundAt(const UWorld* World, const FVector& At, double FromZ)
{
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(FishGround), false);
	const bool bHit = World && World->LineTraceSingleByObjectType(Hit, FVector(At.X, At.Y, FromZ), FVector(At.X, At.Y, FromZ - 700.0), FCollisionObjectQueryParams(ECC_WorldStatic), Params);
	return bHit ? Hit.ImpactPoint.Z : -1.0e6;
}

double AFishingBobber::FloorAt(const UWorld* World, const FVector& At, double WaterZ, double FromZ, const FVector& Beside)
{
	if (!Beside.IsZero())
	{
		const double Here = FloorAt(World, At, WaterZ, FromZ);
		return Here < WaterZ ? Here : FMath::Min(Here, FMath::Max(FloorAt(World, At + Beside, WaterZ, FromZ), FloorAt(World, At - Beside, WaterZ, FromZ)));
	}
	auto Known = [WaterZ](double Z) { return FMath::Abs(Z - WaterZ) < 2.0 ? -1.0e6 : Z; }; // the sea's own surface is no ground
	const double Top = GroundAt(World, At, FromZ);
	if (Top > WaterZ + 12.0)
	{
		// From the water up: planks have an underside
		TArray<FHitResult> Hits;
		World->LineTraceMultiByObjectType(Hits, FVector(At.X, At.Y, WaterZ + 1.0), FVector(At.X, At.Y, Top - 0.5), FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(SCENE_QUERY_STAT(FishPlanks), false));
		for (const FHitResult& Hit : Hits)
		{
			if (!Hit.bStartPenetrating && Hit.ImpactNormal.Z < -0.5)
			{
				return Known(GroundAt(World, At, Hit.ImpactPoint.Z - 1.0));
			}
		}
	}
	return Known(Top);
}

FVector AFishingBobber::SwimOn(const UWorld* World, const FVector& From, const FVector& Spot, double WaterZ, float Clearance, float DeltaTime)
{
	constexpr double Fastest = 700.0;
	const FVector Step = (FMath::VInterpTo(From, Spot, DeltaTime, 14.f) - From).GetClampedToMaxSize(Fastest * DeltaTime);
	FVector Now = From + Step;
	// Where it is, not only where it goes to: Spot may be down in the water again behind the planks it still lies on
	const FVector Beside = FVector::CrossProduct(FVector::UpVector, (Spot - From).GetSafeNormal2D()) * 28.0;
	Now.Z = FMath::Max(Now.Z, FloorAt(World, Now, WaterZ, FMath::Max3(WaterZ, From.Z, Spot.Z) + 130.0, Beside) + Clearance * 0.8);
	return Now;
}

void AFishingBobber::TickFight(float DeltaTime)
{
	Fight.Step(DeltaTime, HandsNow(), GetAnswerLag());
	ServerCounter = Fight.GetCounter();
	ServerMaxTension = Fight.GetWorstTension();
	ShowFight();

	const double Now = GetWorld()->GetTimeSeconds();
	if (BobberState == EFishingBobberState::Reeling && Now - ShoreLookTime > 0.5)
	{
		ShoreLookTime = Now; // he may walk along the edge
		if (const FVector Place = FindShorePlace(); FVector::DistSquared(Place, ShorePlace) > FMath::Square(40.f))
		{
			ShorePlace = Place;
		}
	}
	if (BobberState == EFishingBobberState::Reeling && Fight.GetPhase() == EFishPhase::Shore)
	{
		BobberState = EFishingBobberState::AtShore;
		StateTimer = 0.f;
		ShorePlace = FindShorePlace();
		RefreshShoreTouch();
		Multicast_PlayFishingSFX(0, GetActorLocation());
		ForceNetUpdate();
	}
	FightState = Fight.GetState();
	SetActorLocation(SwimOn(GetWorld(), GetActorLocation(), SwimSpot(), HookSpot.Z, GetSwimClearance(), DeltaTime));
	ServerStepMoreBites();
	if (Fight.GetEnd() == EFishEnd::None && HasReachedLand())
	{
		Fight.Land(); // G-197
	}

	switch (Fight.GetEnd())
	{
	case EFishEnd::Landed:
		SpawnShoreCatchAndFinish();
		break;
	case EFishEnd::Snapped:
		ServerSnapLine();
		break;
	case EFishEnd::GotOff:
		ServerGotOff();
		break;
	default:
		break;
	}
}

void AFishingBobber::SpawnCatches(int32 First, bool bAnybodys)
{
	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = CasterPrisoner;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// G-86: each catch comes down in its own place round the angler, and the fish start for the sea one after the other
	TArray<ESeaCatchType> All = { RolledCatchType };
	All.Append(MoreCatches);
	TArray<float> Kgs = { RolledKg };
	Kgs.Append(MoreKg);
	Kgs.SetNumZeroed(All.Num());
	All.RemoveAt(0, FMath::Min(First, All.Num()));
	Kgs.RemoveAt(0, FMath::Min(First, Kgs.Num()));
	const int32 NumFish = All.FilterByPredicate([](ESeaCatchType Type) { return FRYSeaCatch::IsFish(Type); }).Num();
	int32 Fish = 0;
	FVector From = GetActorLocation() + FVector(0.f, 0.f, 20.f);
	From.Z = FMath::Max(From.Z, GroundAt(GetWorld(), From, FMath::Max(From.Z, CasterPrisoner->GetActorLocation().Z) + 60.0) + 14.0); // G-166
	for (int32 i = 0; i < All.Num(); ++i)
	{
		const FVector Target = ACaughtSeaActor::ShoreSpot(*CasterPrisoner, i, this);
		if (FRYSeaCatch::IsJunk(All[i]))
		{
			UCOMP_SeaJunk::Land(All[i], *CasterPrisoner, From, Target, HookSpot, WaterSurfaceZ); // G-165
			continue;
		}
		if (All[i] == ESeaCatchType::Shark)
		{
			ASeaShark::Land(*CasterPrisoner, From, Target, HookSpot, WaterSurfaceZ, Kgs[i]); // G-164
			UCOMP_PrisonerWatch::HonestWork(CasterPrisoner);
			continue;
		}
		if (ACaughtSeaActor* CatchActor = GetWorld()->SpawnActor<ACaughtSeaActor>(ACaughtSeaActor::StaticClass(), From, FRotator::ZeroRotator, SpawnParams))
		{
			CatchActor->InitCatch(All[i], From, Target, HookSpot, WaterSurfaceZ, CasterPrisoner, Kgs[i]);
			CatchActor->SetPlaceInCatch(Fish++, NumFish);
			UCOMP_PrisonerWatch::HonestWork(CasterPrisoner);
			if (bAnybodys)
			{
				CatchActor->LetAnybody();
			}
		}
	}
}

void AFishingBobber::SpawnShoreCatchAndFinish()
{
	Multicast_PlayFishingSFX(2, GetActorLocation());
	SpawnCatches(0, false);
	ServerFinishSoon();
}

void AFishingBobber::Interact_Implementation(AController* Interactor)
{
	// G-158, the server's grab. Who: any prisoner but the angler, on his feet and with free hands. How far: his own look hit it
	// (250 cm), and the server measures again. How often: the first one has it, the line is empty then
	ACH_Prisoner* Friend = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || bServerFinished || BobberState != EFishingBobberState::AtShore || !FRYSeaCatch::IsFish(RolledCatchType) || !Friend || !IsValid(CasterPrisoner) || Friend == CasterPrisoner
		|| Friend->IsTased() || Friend->IsGettingUp() || FVector::Dist(Friend->GetActorLocation(), GetActorLocation()) > 300.f)
	{
		return;
	}
	FString WhyNot;
	if (!ACaughtSeaActor::CanGrabFromLine(*Friend, RolledCatchType, WhyNot))
	{
		Tell(Friend, WhyNot);
		return;
	}
	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = Friend;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	const FVector At = GetActorLocation();
	ACaughtSeaActor* Fish = GetWorld()->SpawnActor<ACaughtSeaActor>(ACaughtSeaActor::StaticClass(), At, FRotator::ZeroRotator, SpawnParams);
	if (!Fish)
	{
		return;
	}
	Fish->InitCatch(RolledCatchType, At, ACaughtSeaActor::ShoreSpot(*Friend, 0, this), HookSpot, WaterSurfaceZ, Friend, RolledKg);
	UCOMP_PrisonerWatch::HonestWork(CasterPrisoner);
	UCOMP_PrisonerWatch::HonestWork(Friend);
	const FString Name = Friend->GetPlayerState() ? Friend->GetPlayerState()->GetPlayerName() : FString(TEXT("Arkadaşın"));
	Tell(CasterPrisoner, FString::Printf(TEXT("%s balığı kaptı, oltanı yeniden atabilirsin!"), *Name), true);
	Multicast_PlayFishingSFX(2, At);
	SpawnCatches(1, true); // what hangs on the other hooks is for both
	Fish->GrabFromLine(*Friend);
	ServerFinishSoon();
}

FText AFishingBobber::GetInteractPrompt_Implementation() const
{
	// The angler himself heaves it out with the rod
	return BobberState == EFishingBobberState::AtShore && FRYSeaCatch::IsFish(RolledCatchType) && !IsCasterLocalHere() ? RYUseKeys::Line(ERYUse::Take, TEXT("Balığı kap")) : FText::GetEmpty();
}

void AFishingBobber::ServerSnapLine()
{
	Multicast_PlayFishingSFX(3, GetActorLocation());
	Tell(CasterPrisoner, TEXT("Misina koptu! Balık kaçarken sarma, oltayı ters yana yatır."));
	UCOMP_PrisonerWatch::MakeNoise(this, CasterPrisoner, CasterPrisoner->GetActorLocation(), ERYNoise::LineSnap);
	ServerFinishSoon();
}

void AFishingBobber::ServerGotOff()
{
	Multicast_PlayFishingSFX(0, GetActorLocation());
	Tell(CasterPrisoner, Fight.GetRow().bStraightReel ? TEXT("Olta sahipsiz kaldı, misina toplandı.") // G-177: junk hangs there until nobody cares
		: BobberState == EFishingBobberState::AtShore ? TEXT("Balık kıyıda kurtuldu! Gelince fareyi hızla yukarı çek.") : TEXT("Balık iğneden kurtuldu!"));
	ServerFinishSoon();
}

void AFishingBobber::ServerFinishSoon()
{
	if (!HasAuthority() || bServerFinished)
	{
		return;
	}
	bServerFinished = true;
	bIsReelHeld = false;
	if (IsValid(CasterPrisoner))
	{
		CasterPrisoner->ClearActiveBobber(this);
	}
	SetActorHiddenInGame(true);
	SetActorEnableCollision(false);
	ForceNetUpdate();
	SetLifeSpan(0.25f);
}

void AFishingBobber::Debug_ForceCatch(int32 CatchType)
{
	if (HasAuthority())
	{
		ForcedCatchType = CatchType;
	}
}

void AFishingBobber::Debug_ForcePull(float Pull, float Seconds)
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}
	ForcedRun = FMath::Abs(Pull) < 0.15f ? EFishRun::None : Pull > 0.f ? EFishRun::Right : EFishRun::Left;
	ForcedPullUntil = GetWorld()->GetTimeSeconds() + FMath::Max(0.f, Seconds);
	if (BobberState == EFishingBobberState::Reeling)
	{
		Fight.Force(ForcedRun, FMath::Max(0.f, Seconds));
	}
}

// =====================================================================================================================
// Every machine: the same fight
// =====================================================================================================================

FFishHands AFishingBobber::HandsNow() const
{
	FFishHands Hands;
	if (!IsValid(CasterPrisoner))
	{
		return Hands;
	}
	const bool bHere = IsCasterLocalHere();
	Hands.bHeld = bHere && !HasAuthority() ? bLocalReelHeld : bIsReelHeld;
	// The server has every player's own view (his moves bring it); the others see where he looks from his body and head
	const FRotator Aim = bHere || HasAuthority() ? CasterPrisoner->GetControlRotation() : CasterPrisoner->GetBaseAimRotation();
	Hands.Yaw = FMath::FindDeltaAngleDegrees(GetLineYaw(), Aim.Yaw);
	Hands.Pitch = FRotator::NormalizeAxis(Aim.Pitch);
	return Hands;
}

float AFishingBobber::GetLineYaw() const
{
	if (!CasterPrisoner)
	{
		return GetActorRotation().Yaw;
	}
	// In the fight it is the way in, not the fish: who only follows the fish with his eyes does not hold it
	const FVector To = IsReelingForDisplay() ? FVector(HookSpot) : GetActorLocation();
	return (To - CasterPrisoner->GetActorLocation()).GetSafeNormal2D().Rotation().Yaw;
}

float AFishingBobber::GetCounterForViewYaw(float ViewYaw) const
{
	FFishHands Hands = HandsNow();
	Hands.Yaw = FMath::FindDeltaAngleDegrees(GetLineYaw(), ViewYaw);
	return IsReelingForDisplay() ? FFishFight::CounterOf(Fight.GetRun(), Hands, Fight.GetRow(), RodAt(GetRodLevel())) : 1.f;
}

void AFishingBobber::BeginCopy()
{
	Fight.StartFollowing(FFishFightRow::For(static_cast<int32>(RolledCatchType)), RodAt(GetRodLevel()));
	bFightOn = true;
	if (FightState.Phase != EFishPhase::Done)
	{
		Fight.Follow(FightState, 0.f);
	}
	ShowFight();
}

void AFishingBobber::TickCopy(float DeltaTime)
{
	if (!IsReelingForDisplay() || !IsValid(CasterPrisoner))
	{
		return;
	}
	if (!bFightOn)
	{
		BeginCopy();
	}
	Fight.Step(DeltaTime, HandsNow());
	ShowFight();
	SetActorLocation(SwimOn(GetWorld(), GetActorLocation(), SwimSpot(), HookSpot.Z, GetSwimClearance(), DeltaTime));
}

void AFishingBobber::PostNetReceiveLocationAndRotation()
{
	// In the fight every machine knows itself where the fish swims
	if (!IsReelingForDisplay())
	{
		Super::PostNetReceiveLocationAndRotation();
	}
}

void AFishingBobber::OnRep_FightState()
{
	if (bFightOn && IsReelingForDisplay())
	{
		Fight.Follow(FightState, GetAnswerLag());
	}
}

void AFishingBobber::OnRep_BobberState()
{
	if (BobberState == EFishingBobberState::Biting)
	{
		if (LocalBiteSeenTime < 0.0 && GetWorld())
		{
			LocalBiteSeenTime = GetWorld()->GetTimeSeconds();
		}
	}
	else
	{
		LocalBiteSeenTime = -1.0;
	}
	if (BobberState == EFishingBobberState::Floating && bPredictedReeling)
	{
		// The server saw the strike come too late: back to where the bobber floats
		bPredictedReeling = bFightOn = false;
		SetActorLocation(GetReplicatedMovement().Location);
	}
	RefreshHookedCatchVisual();
	RefreshShoreTouch();
}

void AFishingBobber::OnRep_Nibble()
{
	if (Nibble > 0 && URYTactileFX::ShowsCosmetics(this))
	{
		SplashRingAlpha = 0.7f;
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Splash, GetActorLocation(), 0.25f, 1.6f);
	}
}

void AFishingBobber::LocalReelInput(bool bPressed)
{
	if (HasAuthority() || !IsCasterLocalHere() || !GetWorld())
	{
		return;
	}
	bLocalReelHeld = bPressed;
	if (bPressed && BobberState == EFishingBobberState::Biting && !bPredictedReeling)
	{
		const float Reaction = LocalBiteSeenTime >= 0.0 ? static_cast<float>(GetWorld()->GetTimeSeconds() - LocalBiteSeenTime) : 0.f;
		Server_ReactToBite(Reaction);
		if (Reaction <= BiteWindowSeconds)
		{
			bPredictedReeling = true; // the server will agree; the fight starts here now instead of a round trip later
			BeginCopy();
			RefreshHookedCatchVisual();
		}
	}
}

void AFishingBobber::ShowFight()
{
	ReelProgress = Fight.GetProgress();
	LineTension = Fight.GetTension();
	FishStrength = Fight.GetStrength();
	FishPull = Fight.GetPull();
	EscapeDanger = Fight.GetShoreUsed();
	ReelSpeed = FMath::Clamp(GetReelTurn() / 1250.f, 0.f, 1.f);
}

float AFishingBobber::GetReelTurn() const
{
	if (!IsReelingForDisplay())
	{
		return 0.f;
	}
	const EFishPhase Phase = Fight.GetPhase();
	const bool bRuns = Phase == EFishPhase::Run;
	if (Fight.GetRow().bStraightReel)
	{
		return HandsNow().bHeld ? 900.f : 0.f; // G-177: steadily, all the way
	}
	if (!HandsNow().bHeld)
	{
		return bRuns ? -700.f * (1.f - Fight.GetCounter()) : 0.f; // the fish takes line out
	}
	return Phase == EFishPhase::Slack ? 1250.f : bRuns ? 220.f : Phase == EFishPhase::Shore ? 160.f : 560.f;
}

FVector AFishingBobber::SwimSpot() const
{
	return SwimAt(GetWorld(), HookSpot, ShorePlace, Fight.GetProgress(), Fight.GetSide(), Fight.GetDepth(), GetSwimClearance());
}

float AFishingBobber::GetSwimClearance() const
{
	const UStaticMesh* Mesh = FRYSeaCatch::Get(RolledCatchType).Mesh;
	const double Belly = Mesh ? -Mesh->GetBoundingBox().Min.Z * FRYSeaCatch::SizeOf(RolledCatchType, RolledKg) : 8.0;
	return 18.f + static_cast<float>(FMath::Clamp(Belly, 4.0, 45.0)); // it is drawn 17 cm below the bobber (UpdateFish)
}

FVector AFishingBobber::SwimAt(const UWorld* World, const FVector& Hook, const FVector& Edge, float In, float Side, float Depth, float Clearance)
{
	const double Over = FMath::Max(Hook.Z, Edge.Z) + 130.0; // higher than the planks he stands on, lower than what hangs over them
	FVector Spot = FMath::Lerp(Hook, Edge, static_cast<double>(In));
	const FVector Way = (Hook - Edge).GetSafeNormal2D();
	const FVector Right(-Way.Y, Way.X, 0.0); // the angler's right, looking down the line
	auto Ground = [World, Over, &Hook, Beside = Right * 28.0](const FVector& At) { return FloorAt(World, At, Hook.Z, Over, Beside); };
	const float Room = FMath::Min(190.f * (1.f - 0.7f * In), 0.4f * static_cast<float>(FVector::Dist2D(Hook, Edge)));
	// G-166: it runs to the side only as far as there is water, or ground no higher than on its way in
	const FVector Run = Right * (Side < 0.f ? -1.0 : 1.0);
	const double Far = FMath::Abs(Side) * Room;
	const double High = FMath::Max(Hook.Z + 6.0, Ground(Spot) + 25.0);
	double Free = Far;
	for (double Step = 40.0; Step < Far + 40.0; Step += 40.0)
	{
		if (Ground(Spot + Run * FMath::Min(Step, Far)) > High)
		{
			double Good = Step - 40.0, Bad = FMath::Min(Step, Far);
			for (int32 Try = 0; Try < 4; ++Try)
			{
				const double Mid = (Good + Bad) * 0.5;
				(Ground(Spot + Run * Mid) > High ? Bad : Good) = Mid;
			}
			Free = FMath::Max(0.0, Good - 10.0);
			break;
		}
	}
	Spot += Run * Free;
	// In the water until the very end, then up to where he can reach it
	Spot.Z = FMath::Lerp(Hook.Z, Edge.Z, static_cast<double>(FMath::SmoothStep(0.9f, 1.f, In))) - 55.0 * Depth * (1.f - In);
	// ... but never into the ground: up the beach on top of it, and up a step (a rock, the planks) a little before it gets there
	const double Left = FVector::Dist2D(Spot, Edge);
	for (const double Ahead : { 0.0, 20.0, 45.0, 80.0 })
	{
		if (Ahead <= Left)
		{
			Spot.Z = FMath::Max(Spot.Z, Ground(Spot - Way * Ahead) + Clearance - Ahead * 1.3);
		}
	}
	return Spot;
}

bool AFishingBobber::HasReachedLand() const
{
	// Early on it cannot be there yet, whatever hangs over the place where it bit (the planks, a boat)
	if (!IsReelingForDisplay() || BobberState == EFishingBobberState::AtShore || Fight.GetProgress() < 0.15f)
	{
		return false;
	}
	const FVector At = GetActorLocation(), Edge = ShorePlace;
	if (At.Z > HookSpot.Z + 20.0 && FVector::Dist2D(At, Edge) < 500.0)
	{
		return true; // out of the water before his feet
	}
	const double Over = FMath::Max(HookSpot.Z, Edge.Z) + 130.0;
	auto IsDry = [this, Over](const FVector& Where) { return GroundAt(GetWorld(), Where, Over) > HookSpot.Z + 4.0; };
	return IsDry(At) && IsDry((At + Edge) * 0.5); // dry all the way to him: a rock in the water is no shore
}

float AFishingBobber::GetLiftOut() const
{
	return IsReelingForDisplay() ? FMath::Clamp(static_cast<float>(GetActorLocation().Z - HookSpot.Z) / 50.f, 0.f, 1.f) : 0.f;
}

void AFishingBobber::RefreshShoreTouch()
{
	ShoreTouch->SetCollisionEnabled(BobberState == EFishingBobberState::AtShore && !bServerFinished ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

// =====================================================================================================================
// Looks: every machine that shows a picture
// =====================================================================================================================

void AFishingBobber::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (IsHidden() || bServerFinished || !GetWorld())
	{
		return; // finished: it only lives on so its last effect reaches everyone
	}

	WaveClock += DeltaTime;
	if (HasAuthority())
	{
		TickServer(DeltaTime);
		if (bServerFinished || IsActorBeingDestroyed())
		{
			return;
		}
	}
	else
	{
		TickCopy(DeltaTime);
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		TickLooks(DeltaTime);
	}
}

void AFishingBobber::TickLooks(float DeltaTime)
{
	UpdateFloat(DeltaTime);
	UpdateFish(DeltaTime);
	UpdateFishingLineVisual(DeltaTime);
	UpdateMoreHooks();
	if (IsReelingForDisplay())
	{
		UpdateFightFx(DeltaTime);
	}
}

void AFishingBobber::UpdateFloat(float DeltaTime)
{
	const bool bFight = IsReelingForDisplay();
	const EFishPhase Phase = Fight.GetPhase();
	SplashRingAlpha = FMath::Max(0.f, SplashRingAlpha - DeltaTime * 1.4f);

	// The foam: a pulsing ring over a bite; in the fight a wake behind the fish, a swirl where it turns to
	FVector Ring(FMath::Lerp(1.1f, 0.25f, SplashRingAlpha), 0.f, 0.f);
	Ring.Y = Ring.X;
	FVector RingAt = GetActorLocation();
	float RingYaw = 0.f;
	bool bRing = SplashRingAlpha > 0.02f;
	if (BobberState == EFishingBobberState::Biting && !bFight)
	{
		Ring.X = Ring.Y = 0.55f + 0.55f * FMath::Abs(FMath::Sin(WaveClock * 11.f));
		bRing = true;
	}
	else if (bFight)
	{
		RingYaw = GetLineYaw();
		RingAt.Z = HookSpot.Z + 0.5;
		const FVector Right = FRotator(0.f, RingYaw + 90.f, 0.f).Vector();
		const float Beat = FMath::Abs(FMath::Sin(WaveClock * 8.f));
		if (Phase == EFishPhase::Tell)
		{
			const float Grown = FMath::Clamp(Fight.GetPhaseSeconds() / FMath::Max(0.1f, Fight.GetRow().TellSeconds), 0.f, 1.f);
			const float Way = Fight.GetRun() == EFishRun::Left ? -1.f : Fight.GetRun() == EFishRun::Right ? 1.f : 0.f;
			RingAt += Right * (Way * 50.f);
			Ring.X = Ring.Y = FMath::Lerp(0.3f, Way == 0.f ? 0.9f : 1.2f, Grown);
		}
		else
		{
			const float Swims = FMath::Abs(FishPull);
			RingAt -= Right * (FishPull * 45.f);
			Ring.Y = 0.45f + 0.1f * Beat + 1.3f * Swims; // drawn out along its way
			Ring.X = 0.45f + 0.1f * Beat - 0.12f * Swims;
		}
		bRing = GetLiftOut() < 0.3f && Fight.GetDepth() < 0.6f;
	}
	SplashRingMesh->SetVisibility(bRing);
	if (bRing)
	{
		SplashRingMesh->SetWorldLocationAndRotation(RingAt, FRotator(0.f, RingYaw, 0.f));
		SplashRingMesh->SetWorldScale3D(FVector(Ring.X, Ring.Y, 0.015f));
	}

	float OffsetZ = 0.f;
	float ShakeX = 0.f;
	if (bFight)
	{
		const float Wild = 0.25f + FMath::Abs(FishPull);
		OffsetZ = -7.f * (1.f - GetLiftOut()) + FMath::Sin(WaveClock * 22.f) * 4.f * Wild;
		ShakeX = FMath::Sin(WaveClock * 28.f) * 4.f * Wild;
	}
	else if (BobberState == EFishingBobberState::Biting)
	{
		OffsetZ = -24.f + FMath::Sin(WaveClock * 22.f) * 4.f; // right under
		ShakeX = FMath::Sin(WaveClock * 28.f) * 5.f;
	}
	else if (BobberState == EFishingBobberState::Floating)
	{
		// G-158: a nibble only tips it, twice
		OffsetZ = Nibble > 0 ? -6.5f * FMath::Abs(FMath::Sin(WaveClock * 11.f)) : FMath::Sin(WaveClock * 3.2f) * 3.5f;
	}
	BobberTopMesh->SetRelativeLocation(FVector(ShakeX, 0.f, 4.5f + OffsetZ));
	BobberBottomMesh->SetRelativeLocation(FVector(ShakeX, 0.f, -3.5f + OffsetZ));
}

void AFishingBobber::UpdateFish(float DeltaTime)
{
	if (!HookedCatchMesh->IsVisible() || !IsValid(CasterPrisoner))
	{
		return;
	}
	const EFishPhase Phase = Fight.GetPhase();
	const bool bFight = IsReelingForDisplay();
	const bool bAlive = IsLiving();
	const float Pull = bFight ? FMath::Clamp(FishPull / FMath::Max(0.1f, Fight.GetRow().Pull), -1.f, 1.f) : 0.f;
	const float Wild = !bAlive ? 0.15f : !bFight ? 0.7f : Phase == EFishPhase::Slack ? 0.1f : 0.35f + 0.65f * FMath::Max(FMath::Abs(Pull), Fight.GetDepth());

	// It hangs by the mouth and is pulled along; to run it throws its head round to that side
	FRotator Turn(-50.f * Fight.GetDepth(), GetLineYaw() + 180.f - Pull * 105.f + FMath::Sin(WaveClock * (8.f + 18.f * Wild)) * 30.f * Wild, 0.f);
	FVector At = GetActorLocation() - FVector(0.f, 0.f, bFight ? FMath::Lerp(17.f, 8.f, FMath::Abs(Pull)) : 18.f);

	// Worn out it lies on its side at the surface
	const bool bTired = bAlive && bFight && Phase == EFishPhase::Slack;
	FishRoll = FMath::FInterpTo(FishRoll, bTired ? 84.f : 0.f, DeltaTime, 6.f);
	Turn.Roll = FishRoll + FMath::Sin(WaveClock * 12.f) * 16.f * Wild;
	At.Z += FishRoll * 0.13f;

	// In some of its runs it jumps
	bool bInAir = false;
	if (bAlive && bFight && Phase == EFishPhase::Run && Fight.GetRun() != EFishRun::Deep && (Fight.GetSerial() / 3) % 2 == 0)
	{
		const float Leap = (Fight.GetPhaseSeconds() - 0.25f) / 0.62f;
		if (Leap > 0.f && Leap < 1.f)
		{
			bInAir = true;
			At.Z += FMath::Sin(Leap * PI) * 70.f;
			Turn.Pitch = FMath::Cos(Leap * PI) * 55.f;
		}
	}
	if (bInAir != bJumping)
	{
		bJumping = bInAir;
		URYTactileFX::Burst(this, FVector(At.X, At.Y, HookSpot.Z + 2.0), FVector::UpVector, FRYBurstParams::Splash(12), ReelSplashNiagara);
		URYTactileFX::Sound(this, SplashSound, ERYProcSfx::Splash, At, 0.6f, bInAir ? 1.2f : 0.9f);
	}

	if (bFight && Phase == EFishPhase::Shore)
	{
		// It thrashes at the edge; the held button lifts it bit by bit
		Turn.Yaw += FMath::Sin(WaveClock * 13.f) * 40.f;
		Turn.Pitch = FMath::Sin(WaveClock * 17.f) * 32.f;
		Turn.Roll = FMath::Sin(WaveClock * 11.f) * 60.f;
		At.Z += FMath::Abs(FMath::Sin(WaveClock * 9.f)) * 14.f + 45.f * Fight.GetLift() + 10.f;
	}
	// G-163: a long one hangs by its mouth and not by its middle
	const float Nose = HookedCatchMesh->GetStaticMesh() ? HookedCatchMesh->GetStaticMesh()->GetBoundingBox().Max.X * HookedCatchMesh->GetRelativeScale3D().X : 0.f;
	At -= Turn.Vector() * FMath::Max(0.f, Nose - 28.f);
	HookedCatchMesh->SetWorldLocationAndRotation(At, Turn);
}

void AFishingBobber::UpdateFishingLineVisual(float DeltaTime)
{
	if (!FishingLineMesh || !CasterPrisoner)
	{
		return;
	}

	const FVector RodTip = CasterPrisoner->GetFishingRodTipWorldLocation();
	const FVector BobberLoc = GetActorLocation();
	const FVector Delta = BobberLoc - RodTip;
	const float Dist = Delta.Size();

	if (Dist < 5.f)
	{
		FishingLineMesh->SetVisibility(false);
		for (UStaticMeshComponent* S : LineSegs)
		{
			if (S) { S->SetVisibility(false); }
		}
		return;
	}

	// G-15: a line in pieces, so it can sag when slack and bow to the side the fish pulls
	constexpr int32 NumSeg = 10;
	if (LineSegs.Num() < NumSeg - 1)
	{
		UStaticMesh* SegMesh = LineSegmentMesh ? LineSegmentMesh.Get() : FishingLineMesh->GetStaticMesh().Get();
		while (LineSegs.Num() < NumSeg - 1)
		{
			UStaticMeshComponent* S = NewObject<UStaticMeshComponent>(this);
			S->SetStaticMesh(SegMesh);
			if (!LineSegmentMesh)
			{
				S->SetMaterial(0, FishingLineMesh->GetMaterial(0)); // the stand-in cylinder wears the painted line colour
			}
			S->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			S->SetCastShadow(false);
			S->SetupAttachment(BobberRoot);
			S->RegisterComponent();
			LineSegs.Add(S);
		}
	}

	// G-158: a slack curve, then dead straight; pale, then red
	const bool bFight = IsReelingForDisplay();
	const EFishPhase Phase = Fight.GetPhase();
	const float Tension = bFight ? LineTension : 0.f;
	const bool bHeld = bFight && HandsNow().bHeld;
	const float Want = !bFight ? 0.f : Fight.GetRow().bStraightReel ? (bHeld ? 0.85f : 0.3f) : Phase == EFishPhase::Slack ? (bHeld ? 0.45f : 0.05f) : Phase == EFishPhase::Run || Phase == EFishPhase::Shore ? 0.85f
		: Phase == EFishPhase::Tell ? 0.7f : bHeld ? 0.6f : 0.3f;
	Taut = FMath::FInterpTo(Taut, FMath::Max(Want, FMath::Min(1.f, Tension * 1.25f)), DeltaTime, 7.f);
	const float Red = FMath::SmoothStep(0.3f, 1.f, Tension);
	if (LineInk && FMath::Abs(Red - Redness) > 0.01f)
	{
		Redness = Red;
		LineInk->SetVectorParameterValue(TEXT("Color"), FMath::Lerp(FLinearColor(0.85f, 0.88f, 0.90f), FLinearColor(0.95f, 0.05f, 0.03f), Red));
	}

	const FVector Dir = Delta / Dist;
	FVector Right = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();
	if (Right.IsNearlyZero())
	{
		Right = FVector::RightVector;
	}
	const float Sag = Dist * (BobberState == EFishingBobberState::Flying ? 0.02f : 0.09f) * (1.f - Taut);
	const float Tremble = FMath::Max(0.f, Tension - 0.6f) * 9.f * FMath::Sin(WaveClock * 95.f);
	const float Bow = bFight ? FishPull * Dist * 0.07f * (1.f - Tension) : 0.f;
	const FVector Mid = 0.5f * (RodTip + BobberLoc);
	const FVector Ctrl = Mid - FVector(0.f, 0.f, (Sag + Tremble) * 2.f) + Right * (Bow * 2.f);
	LocalLineBowCm = FMath::Abs(Bow);

	auto Curve = [&](float T)
	{
		const float U = 1.f - T;
		return RodTip * (U * U) + Ctrl * (2.f * U * T) + BobberLoc * (T * T);
	};
	// Fit any piece mesh: its bounds give the length along Z and the thickness (the stand-in cylinder is 100 x 100 cm)
	FVector PieceSize(100.f);
	if (const UStaticMesh* PieceMesh = FishingLineMesh->GetStaticMesh())
	{
		PieceSize = PieceMesh->GetBoundingBox().GetSize().ComponentMax(FVector(0.01f));
	}
	const float Thick = (0.6f + 0.35f * Red) / FMath::Max(PieceSize.X, PieceSize.Y);
	for (int32 i = 0; i < NumSeg; ++i)
	{
		UStaticMeshComponent* S = i == 0 ? FishingLineMesh.Get() : (LineSegs.IsValidIndex(i - 1) ? LineSegs[i - 1].Get() : nullptr);
		if (!S)
		{
			continue;
		}
		const FVector A = Curve(static_cast<float>(i) / NumSeg);
		const FVector B = Curve(static_cast<float>(i + 1) / NumSeg);
		const FVector D = B - A;
		const float Len = D.Size();
		S->SetVisibility(Len > 0.5f);
		S->SetWorldLocation(0.5f * (A + B));
		S->SetWorldRotation(FRotationMatrix::MakeFromZ(D.GetSafeNormal()).Rotator());
		S->SetWorldScale3D(FVector(Thick, Thick, (Len + 0.4f) / PieceSize.Z));
	}
}

void AFishingBobber::UpdateFightFx(float DeltaTime)
{
	const EFishPhase Phase = Fight.GetPhase();
	const FVector Surface(GetActorLocation().X, GetActorLocation().Y, FMath::Max(HookSpot.Z, GetActorLocation().Z) + 2.0);
	const float Pull = FMath::Abs(FishPull);

	// Every turn of the fight is heard and seen once
	if (LookSerial != Fight.GetSerial())
	{
		LookSerial = Fight.GetSerial();
		const float Way = Fight.GetRun() == EFishRun::Left ? -1.f : Fight.GetRun() == EFishRun::Right ? 1.f : 0.f;
		if (Phase == EFishPhase::Tell)
		{
			// The swirl on the side it is going to: this is what the angler answers
			const FVector Side = FRotator(0.f, GetLineYaw() + 90.f, 0.f).Vector() * (Way * 55.f);
			URYTactileFX::Burst(this, Surface + Side, (FVector::UpVector + Side.GetSafeNormal() * 0.8f).GetSafeNormal(), FRYBurstParams::Splash(7), ReelSplashNiagara);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Splash, Surface, 0.4f, Way == 0.f ? 0.7f : 1.3f);
		}
		else if (Phase == EFishPhase::Run && IsLiving())
		{
			URYTactileFX::Sound(this, SplashSound, ERYProcSfx::Splash, Surface, 0.7f, Way == 0.f ? 0.75f : 1.f);
		}
		SplashClock = 0.f;
	}

	// splashes where the fish thrashes, faster while it runs; none while it is deep, hardly any when it is worn out
	SplashClock -= DeltaTime;
	const bool bLiesStill = Fight.GetRow().bStraightReel && ReelSpeed < 0.02f; // G-177: junk splashes only where it is dragged
	if (SplashClock <= 0.f && Phase != EFishPhase::Slack && Fight.GetDepth() < 0.5f && !bJumping && !bLiesStill)
	{
		const bool bEdge = Phase == EFishPhase::Shore;
		SplashClock = bEdge ? 0.3f : FMath::Lerp(0.8f, 0.2f, FMath::Min(1.f, Pull));
		++LocalSplashes;
		URYTactileFX::Burst(this, Surface, FVector::UpVector, FRYBurstParams::Splash(bEdge ? 7 : 4 + FMath::RoundToInt(Pull * 8.f)), ReelSplashNiagara);
		if (LocalSplashes % 3 == 0 && (Pull > 0.5f || bEdge))
		{
			URYTactileFX::Sound(this, SplashSound, ERYProcSfx::Splash, Surface, 0.45f + 0.3f * Pull, FMath::FRandRange(0.9f, 1.15f));
		}
	}
	if (!IsValid(CasterPrisoner))
	{
		return;
	}

	// the line strains above 0.6, higher and higher; at 0.85 it crackles once: the last warning
	const bool bMine = CasterPrisoner->IsLocallyControlled();
	const FVector Tip = CasterPrisoner->GetFishingRodTipWorldLocation();
	CreakClock -= DeltaTime;
	if (LineTension > 0.6f && CreakClock <= 0.f)
	{
		const float Near = FMath::Clamp((LineTension - 0.6f) / 0.4f, 0.f, 1.f);
		CreakClock = FMath::Lerp(0.5f, 0.22f, Near);
		++LocalCreaks;
		URYTactileFX::Sound(this, LineCreakSound, ERYProcSfx::Strain, Tip, 0.4f + 0.5f * Near, 0.9f + 1.1f * Near);
		if (bMine)
		{
			URYTactileFX::Kick(CasterPrisoner, 0.05f + 0.12f * Near);
		}
	}
	if (LineTension > 0.85f && !bWarned)
	{
		bWarned = true;
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Tip, 0.45f, 2.2f);
		if (bMine)
		{
			URYTactileFX::Kick(CasterPrisoner, 0.3f);
		}
	}
	else if (LineTension < 0.7f)
	{
		bWarned = false;
	}

	// his own reel ticks: fast when the line comes in freely
	if (bMine)
	{
		TickClock -= DeltaTime * FMath::Abs(GetReelTurn()) / 1250.f;
		if (TickClock <= 0.f)
		{
			TickClock = 0.16f;
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Tip, 0.14f, GetReelTurn() < 0.f ? 0.8f : 1.5f);
		}
	}
}

void AFishingBobber::Multicast_PlayFishingSFX_Implementation(int32 SfxType, const FVector& Location)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	USoundBase* SoundToPlay = nullptr;
	SplashRingAlpha = SfxType == 2 ? SplashRingAlpha : 1.f;
	if (SfxType == 0)
	{
		SoundToPlay = SplashSound;
	}
	else if (SfxType == 1)
	{
		SoundToPlay = BiteSound;
		URYTactileFX::Burst(this, Location, FVector::UpVector, FRYBurstParams::Splash(10), ReelSplashNiagara); // G-158: no nibble looks like this
	}
	else if (SfxType == 2)
	{
		SoundToPlay = CatchSound;
	}
	else if (SfxType == 3)
	{
		// G-15: the line snapped
		URYTactileFX::Sound(this, LineSnapSound, ERYProcSfx::Crack, CasterPrisoner ? CasterPrisoner->GetFishingRodTipWorldLocation() : Location, 0.9f, 1.6f);
		URYTactileFX::Burst(this, Location, FVector::UpVector, FRYBurstParams::Splash(16), ReelSplashNiagara);
		if (CasterPrisoner && CasterPrisoner->IsLocallyControlled())
		{
			URYTactileFX::Kick(CasterPrisoner, 0.6f);
		}
	}

	if (SoundToPlay)
	{
		UGameplayStatics::PlaySoundAtLocation(this, SoundToPlay, Location, 1.0f);
	}
}

void AFishingBobber::RefreshHookedCatchVisual()
{
	if (!HookedCatchMesh)
	{
		return;
	}

	const bool bShowCatch = IsReelingForDisplay() || BobberState == EFishingBobberState::Biting;
	HookedCatchMesh->SetVisibility(bShowCatch);
	if (!bShowCatch)
	{
		return;
	}

	FVector ScaleToUse;
	if (UStaticMesh* MeshToUse = MeshFor(RolledCatchType, RolledKg, ScaleToUse))
	{
		HookedCatchMesh->SetStaticMesh(MeshToUse);
		HookedCatchMesh->SetRelativeScale3D(ScaleToUse);
	}
}


UStaticMesh* AFishingBobber::MeshFor(ESeaCatchType Type, float Kg, FVector& OutScale) const
{
	UStaticMesh* Mesh = FRYSeaCatch::Get(Type).Mesh;
	OutScale = FVector(FRYSeaCatch::SizeOf(Type, Kg));
	if (Mesh && !FRYSeaCatch::IsFish(Type))
	{
		OutScale = FVector(FMath::Min(1.0, 46.0 / FMath::Max(1.0, Mesh->GetBoundingBox().GetSize().GetMax()))); // G-165: the helmet and the ring would hide the float
	}
	return Mesh;
}


// ---------------------------------------------------------------------------------------------------------------------
// G-86: the other hooks. While the first catch is reeled in, a fish may take each of them

int32 AFishingBobber::GetHookCount() const
{
	return UCOMP_PrisonerTools::GetHooks(GetRodLevel());
}

void AFishingBobber::ServerRollMoreBites()
{
	MoreCatches.Reset();
	MoreKg.Reset();
	NextBites.Reset();
	const int32 More = GetHookCount() - 1;
	for (int32 i = 0; i < More; ++i)
	{
		if (ForcedMoreBites >= 0 ? i < ForcedMoreBites : FMath::FRand() < MoreBiteChance)
		{
			NextBites.Add(FMath::FRandRange(0.06f, 0.6f)); // the last one while the float is still well out
		}
	}
	NextBites.Sort();
}

void AFishingBobber::ServerStepMoreBites()
{
	if (NextBites.IsEmpty() || ReelProgress < NextBites[0])
	{
		return;
	}
	NextBites.RemoveAt(0, 1, EAllowShrinking::No);
	MoreCatches.Add(FRYSeaCatch::Pick(ESeaTier::Common, FMath::FRand())); // rare ones and junk only at the first hook
	MoreKg.Add(FRYSeaCatch::RollKg(MoreCatches.Last()));
	RefreshHookedCatchVisual();
	Multicast_PlayFishingSFX(1, GetActorLocation());
	Tell(CasterPrisoner, FString::Printf(TEXT("Bir balık daha takıldı! (%d)"), GetCatchCount()), true);
}

int32 AFishingBobber::GetShownMoreCatches() const
{
	int32 Shown = 0;
	for (const UStaticMeshComponent* Fish : MoreCatchMeshes)
	{
		Shown += Fish && Fish->IsVisible() && Fish->GetStaticMesh() ? 1 : 0;
	}
	return Shown;
}

void AFishingBobber::UpdateMoreHooks()
{
	const int32 More = GetHookCount() - 1;
	if (More <= 0 || !IsValid(CasterPrisoner))
	{
		return;
	}
	if (!HooksMesh)
	{
		HooksMesh = NewObject<UInstancedStaticMeshComponent>(this);
		HooksMesh->SetStaticMesh(UCOMP_PrisonerTools::GetHookMesh());
		LeaderMesh = NewObject<UStaticMeshComponent>(this);
		LeaderMesh->SetStaticMesh(FishingLineMesh->GetStaticMesh());
		LeaderMesh->SetMaterial(0, FishingLineMesh->GetMaterial(0));
		for (UStaticMeshComponent* Part : { static_cast<UStaticMeshComponent*>(HooksMesh), LeaderMesh.Get() })
		{
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCastShadow(false);
			Part->SetupAttachment(BobberRoot);
			Part->RegisterComponent();
		}
	}
	while (MoreCatchMeshes.Num() < MoreCatches.Num())
	{
		UStaticMeshComponent* Fish = NewObject<UStaticMeshComponent>(this);
		Fish->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Fish->SetCastShadow(false);
		Fish->SetupAttachment(BobberRoot);
		Fish->RegisterComponent();
		MoreCatchMeshes.Add(Fish);
	}

	const bool bPulled = IsReelingForDisplay();
	const float Lift = GetLiftOut();
	const FVector ToRod = (CasterPrisoner->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
	const FVector Trails = (-ToRod * 0.96f - FVector::UpVector * 0.28f).GetSafeNormal();
	const FVector Along = BobberState == EFishingBobberState::LandedOnGround ? ToRod
		: bPulled ? FMath::Lerp(Trails, -FVector::UpVector, FMath::Min(1.f, Lift * 2.5f)).GetSafeNormal() : -FVector::UpVector;
	const FVector Top = GetActorLocation() - FVector(0.f, 0.f, 4.f);
	const FVector Side = FVector::CrossProduct(FVector::UpVector, ToRod);
	auto HookAt = [&](int32 i) { return Top + Along * (22.f + HookSpacing * (i + 1)); };

	const FVector PieceSize = LeaderMesh->GetStaticMesh() ? LeaderMesh->GetStaticMesh()->GetBoundingBox().GetSize().ComponentMax(FVector(0.01f)) : FVector(100.f);
	const FVector End = HookAt(More - 1);
	const float Thick = 0.5f / FMath::Max(PieceSize.X, PieceSize.Y);
	LeaderMesh->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Along).ToQuat(), 0.5f * (Top + End), FVector(Thick, Thick, FVector::Dist(Top, End) / PieceSize.Z)));

	TArray<FTransform> Hooks;
	for (int32 i = 0; i < More; ++i)
	{
		const float Sway = FMath::Sin(WaveClock * 5.f + i * 1.7f) * (bPulled ? 16.f : 5.f);
		Hooks.Add(FTransform(FRotator(Sway, ToRod.Rotation().Yaw + (i % 2 ? 180.f : 0.f), 0.f), HookAt(i), FVector(1.4f)));
	}
	if (HooksMesh->GetInstanceCount() != More)
	{
		HooksMesh->ClearInstances();
		HooksMesh->AddInstances(Hooks, false, true);
	}
	else
	{
		HooksMesh->BatchUpdateInstancesTransforms(0, Hooks, true, true, true);
	}

	for (int32 i = 0; i < MoreCatchMeshes.Num(); ++i)
	{
		UStaticMeshComponent* Fish = MoreCatchMeshes[i];
		const bool bOn = bPulled && MoreCatches.IsValidIndex(i);
		Fish->SetVisibility(bOn);
		if (!bOn)
		{
			continue;
		}
		FVector Scale;
		if (UStaticMesh* Mesh = MeshFor(MoreCatches[i], MoreKg.IsValidIndex(i) ? MoreKg[i] : 0.f, Scale))
		{
			Fish->SetStaticMesh(Mesh);
		}
		// Behind the float it swims, to one side and the other; out of the water it hangs by its mouth and thrashes
		const float Beat = WaveClock * (17.f + i * 1.3f) + i * 2.1f;
		const float Left = i % 2 ? -1.f : 1.f;
		const FRotator Swims(0.f, ToRod.Rotation().Yaw + FMath::Sin(Beat) * 24.f - FishPull * 40.f, FMath::Sin(Beat * 0.7f) * 18.f);
		const FRotator Hangs(82.f + FMath::Sin(Beat * 0.8f) * 9.f, ToRod.Rotation().Yaw + Left * 60.f, FMath::Sin(Beat) * 14.f);
		const FQuat Turn = FQuat::Slerp(Swims.Quaternion(), Hangs.Quaternion(), FMath::Min(1.f, Lift * 2.5f));
		const float NoseX = Fish->GetStaticMesh() ? Fish->GetStaticMesh()->GetBoundingBox().Max.X * Scale.X : 15.f;
		const FVector Mouth = HookAt(i) + Side * (Left * 13.f * (1.f - Lift)) - FVector(0.f, 0.f, 11.f);
		Fish->SetWorldTransform(FTransform(Turn, Mouth - Turn.RotateVector(FVector(NoseX, 0.f, 0.f)), Scale));
	}
}
