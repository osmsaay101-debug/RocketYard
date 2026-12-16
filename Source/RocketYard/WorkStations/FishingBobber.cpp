#include "WorkStations/FishingBobber.h"
#include "Player/CH_Prisoner.h"
#include "Core/PC_PrisonerController.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"
#include "EngineUtils.h"
#include "Engine/NetConnection.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/PlayerState.h"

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

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MackerelFinder(TEXT("/Game/Art/Fishing/SM_Fish_Mackerel.SM_Fish_Mackerel"));
	if (MackerelFinder.Succeeded()) { Mesh_Mackerel = MackerelFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SnapperFinder(TEXT("/Game/Art/Fishing/SM_Fish_Snapper.SM_Fish_Snapper"));
	if (SnapperFinder.Succeeded()) { Mesh_Snapper = SnapperFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BootFinder(TEXT("/Game/Art/Fishing/SM_Catch_YellowBoot.SM_Catch_YellowBoot"));
	if (BootFinder.Succeeded()) { Mesh_YellowBoot = BootFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> NeckFinder(TEXT("/Game/Art/Fishing/SM_Catch_GoldNecklace.SM_Catch_GoldNecklace"));
	if (NeckFinder.Succeeded()) { Mesh_GoldNecklace = NeckFinder.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> SplashSfx(TEXT("/Game/Audio/Environment/SFX_Fish_Splash.SFX_Fish_Splash"));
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
	// F4-06: the caster's own client runs the reel itself, so it does not get these back from the server
	DOREPLIFETIME_CONDITION(AFishingBobber, ReelSpeed, COND_SkipOwner);
	DOREPLIFETIME_CONDITION(AFishingBobber, ReelProgress, COND_SkipOwner);
	DOREPLIFETIME_CONDITION(AFishingBobber, EscapeDanger, COND_SkipOwner);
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
	if (FishingLineMesh)
	{
		if (UMaterialInstanceDynamic* LineMID = FishingLineMesh->CreateAndSetMaterialInstanceDynamic(0))
		{
			LineMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.85f, 0.88f, 0.90f, 1.f));
		}
	}

	RefreshHookedCatchVisual();
	SetLifeSpan(60.f);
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
	if (BobberState != EFishingBobberState::Reeling && BobberState != EFishingBobberState::Biting)
	{
		bPredictedReeling = false;
	}
	RefreshHookedCatchVisual();
}

void AFishingBobber::StepReelSim(float Dt, bool bHeld, float& Speed, float& Progress, float& Danger)
{
	Speed = FMath::Clamp(Speed + (bHeld ? 0.85f : -0.68f) * Dt, 0.f, 1.f);

	// Sweet spot = [0.32 .. 0.68]
	if (Speed >= 0.32f && Speed <= 0.68f)
	{
		Danger = FMath::Max(0.f, Danger - Dt * 0.45f);
		Progress = FMath::Min(1.f, Progress + Dt * 0.27f); // ~3.7 s of steady reeling
	}
	else if (Speed < 0.32f)
	{
		Danger += Dt * 0.30f;
		Progress = FMath::Max(0.f, Progress - Dt * 0.04f);
	}
	else
	{
		Danger += Dt * 0.38f;
		Progress = FMath::Min(0.94f, Progress + Dt * 0.08f);
	}
}

bool AFishingBobber::IsCasterLocalHere() const
{
	return CasterPrisoner && CasterPrisoner->IsLocallyControlled();
}

float AFishingBobber::GetRemoteAllowance() const
{
	if (!CasterPrisoner || IsCasterLocalHere())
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
	// Never more than 0.6 s extra, whatever the connection claims
	return FMath::Clamp(Rtt, 0.f, 0.6f) + 0.1f;
}

void AFishingBobber::ServerTryStartReeling(bool bFromRemote, float ClientReactionSeconds)
{
	if (!HasAuthority() || BobberState != EFishingBobberState::Biting || !GetWorld())
	{
		return;
	}
	// The client says how long it took after it saw the bite; the server only lets that cover the round trip
	const double Elapsed = GetWorld()->GetTimeSeconds() - BiteStartTime;
	bool bInTime = Elapsed <= BiteWindowSeconds + (bFromRemote ? GetRemoteAllowance() : 0.f);
	if (bFromRemote && !(ClientReactionSeconds >= 0.f && ClientReactionSeconds <= BiteWindowSeconds + 0.02f))
	{
		bInTime = false;
	}
	if (!bInTime)
	{
		ServerFishTookBait();
		return;
	}

	ReelSpeed = 0.48f; // Start inside the sweet spot so the player has reaction time
	ReelProgress = 0.f;
	EscapeDanger = 0.f;
	bIsReelHeld = true;
	BobberState = EFishingBobberState::Reeling;
	ReelStartTime = LastReelReportTime = GetWorld()->GetTimeSeconds();
	RefreshHookedCatchVisual();
}

void AFishingBobber::ServerFishTookBait()
{
	if (APC_PrisonerController* PC = CasterPrisoner ? Cast<APC_PrisonerController>(CasterPrisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("KACIRDIN! Balik yemi kapip kacti, bekle...")), ENotifySeverity::Warning);
	}
	Multicast_PlayFishingSFX(0, GetActorLocation());
	BobberState = EFishingBobberState::Floating;
	StateTimer = 0.f;
	BiteWaitDuration = FMath::FRandRange(2.4f, 5.2f);
	bIsReelHeld = false;
	RefreshHookedCatchVisual();
}

void AFishingBobber::BeginLocalReel()
{
	bPredictedReeling = true;
	ReelSpeed = 0.48f;
	ReelProgress = 0.f;
	EscapeDanger = 0.f;
	ReportClock = 0.f;
	RefreshHookedCatchVisual();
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
			BeginLocalReel(); // the server will agree; start reeling now instead of a round trip later
		}
	}
}

void AFishingBobber::Server_ReactToBite_Implementation(float ClientReactionSeconds)
{
	// Who: only the caster's own connection can call this (the bobber is owned by its prisoner).
	// How far / how often: one reaction per bite; it only counts while the server is in the bite.
	ServerTryStartReeling(true, ClientReactionSeconds);
}

void AFishingBobber::Server_ReportReel_Implementation(float InSpeed, float InProgress, float InDanger, bool bHeld)
{
	// Who: only the caster's connection (owner). How often: any rate, it gains nothing, because the progress the
	// server accepts is capped by how long it has itself been reeling (0.27 per second, the best possible play).
	if (BobberState != EFishingBobberState::Reeling || IsCasterLocalHere() || !GetWorld()
		|| !FMath::IsFinite(InSpeed) || !FMath::IsFinite(InProgress) || !FMath::IsFinite(InDanger))
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	const float Elapsed = static_cast<float>(Now - ReelStartTime);
	const float MaxProgress = FMath::Min(1.f, 0.27f * (Elapsed + GetRemoteAllowance()) + 0.03f);
	if (InProgress > MaxProgress + KINDA_SMALL_NUMBER)
	{
		++ClampedReelReports;
	}
	ReelProgress = FMath::Clamp(InProgress, 0.f, MaxProgress);
	ReelSpeed = FMath::Clamp(InSpeed, 0.f, 1.f);
	EscapeDanger = FMath::Clamp(InDanger, 0.f, 1.f);
	bIsReelHeld = bHeld;
	LastReelReportTime = Now;
}

void AFishingBobber::RefreshHookedCatchVisual()
{
	if (!HookedCatchMesh)
	{
		return;
	}

	const bool bShowCatch = (BobberState == EFishingBobberState::Reeling || BobberState == EFishingBobberState::Biting);
	HookedCatchMesh->SetVisibility(bShowCatch);
	if (!bShowCatch)
	{
		return;
	}

	UStaticMesh* MeshToUse = Mesh_Mackerel;
	FVector ScaleToUse(1.35f);
	switch (RolledCatchType)
	{
	case ESeaCatchType::Mackerel:     MeshToUse = Mesh_Mackerel;     ScaleToUse = FVector(1.35f); break;
	case ESeaCatchType::Snapper:      MeshToUse = Mesh_Snapper;      ScaleToUse = FVector(1.35f); break;
	case ESeaCatchType::YellowBoot:   MeshToUse = Mesh_YellowBoot;   ScaleToUse = FVector(1.15f); break;
	case ESeaCatchType::GoldNecklace: MeshToUse = Mesh_GoldNecklace; ScaleToUse = FVector(1.45f); break;
	}
	if (MeshToUse)
	{
		HookedCatchMesh->SetStaticMesh(MeshToUse);
		HookedCatchMesh->SetRelativeScale3D(ScaleToUse);
	}
}

void AFishingBobber::LaunchFromCaster(ACH_Prisoner* InCaster, const FVector& InitialVelocity)
{
	CasterPrisoner = InCaster;
	Velocity = InitialVelocity;
	BobberState = EFishingBobberState::Flying;
	StateTimer = 0.f;
	BiteWaitDuration = FMath::FRandRange(2.4f, 5.2f);
}

void AFishingBobber::Multicast_PlayFishingSFX_Implementation(int32 SfxType, const FVector& Location)
{
	USoundBase* SoundToPlay = nullptr;
	if (SfxType == 0)
	{
		SoundToPlay = SplashSound;
		SplashRingAlpha = 1.f;
	}
	else if (SfxType == 1)
	{
		SoundToPlay = BiteSound;
		SplashRingAlpha = 1.f;
	}
	else if (SfxType == 2)
	{
		SoundToPlay = CatchSound;
	}

	if (SoundToPlay)
	{
		UGameplayStatics::PlaySoundAtLocation(this, SoundToPlay, Location, 1.0f);
	}
}

void AFishingBobber::UpdateFishingLineVisual()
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
		return;
	}

	FishingLineMesh->SetVisibility(true);
	const FVector MidPoint = 0.5f * (RodTip + BobberLoc);
	const FRotator LineRot = FRotationMatrix::MakeFromZ(Delta.GetSafeNormal()).Rotator();
	FishingLineMesh->SetWorldLocation(MidPoint);
	FishingLineMesh->SetWorldRotation(LineRot);
	FishingLineMesh->SetWorldScale3D(FVector(0.006f, 0.006f, Dist / 100.f));
}

void AFishingBobber::SetReelHeld(bool bHeld)
{
	if (!HasAuthority())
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

void AFishingBobber::HandleReelInput()
{
	if (!HasAuthority())
	{
		return;
	}

	if (BobberState == EFishingBobberState::Reeling)
	{
		bIsReelHeld = true;
		return;
	}
	if (BobberState == EFishingBobberState::Biting)
	{
		// Clicked as the fish bit, before this player's screen showed it
		ServerTryStartReeling(!IsCasterLocalHere(), 0.f);
		return;
	}

	// Reeling back while floating, flying, or on ground cancels cast cleanly
	if (CasterPrisoner)
	{
		CasterPrisoner->ClearActiveBobber(this);
	}
	Destroy();
}

void AFishingBobber::SpawnShoreCatchAndFinish()
{
	if (!HasAuthority() || !CasterPrisoner || !GetWorld())
	{
		Destroy();
		return;
	}

	Multicast_PlayFishingSFX(2, GetActorLocation());

	const FVector CasterLoc = CasterPrisoner->GetActorLocation();
	const FVector Forward2D = CasterPrisoner->GetActorForwardVector().GetSafeNormal2D();
	const FVector RodTip = CasterPrisoner->GetFishingRodTipWorldLocation();

	// Resolve dry shore ground point right in front of the angler so catch lands cleanly on pier/beach
	FVector ShoreTarget = CasterLoc + Forward2D * 85.f - FVector(0.f, 0.f, 75.f);
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);
	Params.AddIgnoredActor(CasterPrisoner);

	FHitResult ShoreHit;
	const FVector FrontStart = CasterLoc + Forward2D * 105.f + FVector(0.f, 0.f, 120.f);
	const FVector FrontEnd = CasterLoc + Forward2D * 105.f - FVector(0.f, 0.f, 180.f);
	if (GetWorld()->LineTraceSingleByChannel(ShoreHit, FrontStart, FrontEnd, ECC_Visibility, Params)
		&& !USeaWaterLibrary::IsPointInWater(this, ShoreHit.ImpactPoint - FVector(0.f, 0.f, 8.f)))
	{
		ShoreTarget = ShoreHit.ImpactPoint + FVector(0.f, 0.f, 8.f);
	}
	else if (GetWorld()->LineTraceSingleByChannel(ShoreHit, CasterLoc + FVector(0.f, 0.f, 80.f), CasterLoc - FVector(0.f, 0.f, 160.f), ECC_Visibility, Params)
		&& !USeaWaterLibrary::IsPointInWater(this, ShoreHit.ImpactPoint - FVector(0.f, 0.f, 4.f)))
	{
		ShoreTarget = ShoreHit.ImpactPoint + Forward2D * 28.f + FVector(0.f, 0.f, 8.f);
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = CasterPrisoner;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (ACaughtSeaActor* CatchActor = GetWorld()->SpawnActor<ACaughtSeaActor>(ACaughtSeaActor::StaticClass(), RodTip, FRotator::ZeroRotator, SpawnParams))
	{
		CatchActor->InitCatch(RolledCatchType, RodTip, ShoreTarget, WaterHookLoc, WaterSurfaceZ, CasterPrisoner);
	}

	CasterPrisoner->ClearActiveBobber(this);
	Destroy();
}

void AFishingBobber::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	WaveClock += DeltaTime;
	UpdateFishingLineVisual();

	if (SplashRingMesh)
	{
		if (BobberState == EFishingBobberState::Reeling || BobberState == EFishingBobberState::Biting)
		{
			SplashRingMesh->SetVisibility(true);
			const float Pulse = 0.55f + 0.55f * FMath::Abs(FMath::Sin(WaveClock * 11.f));
			SplashRingMesh->SetRelativeScale3D(FVector(Pulse, Pulse, 0.015f));
		}
		else if (SplashRingAlpha > 0.f)
		{
			SplashRingAlpha = FMath::Max(0.f, SplashRingAlpha - DeltaTime * 1.4f);
			SplashRingMesh->SetVisibility(SplashRingAlpha > 0.02f);
			const float RingScale = FMath::Lerp(1.1f, 0.25f, SplashRingAlpha);
			SplashRingMesh->SetRelativeScale3D(FVector(RingScale, RingScale, 0.015f));
		}
		else
		{
			SplashRingMesh->SetVisibility(false);
		}
	}

	if (BobberTopMesh && BobberBottomMesh)
	{
		float OffsetZ = 0.f;
		float ShakeX = 0.f;
		if (BobberState == EFishingBobberState::Floating)
		{
			OffsetZ = FMath::Sin(WaveClock * 3.2f) * 3.5f;
		}
		else if (BobberState == EFishingBobberState::Reeling || BobberState == EFishingBobberState::Biting)
		{
			OffsetZ = -10.f + FMath::Sin(WaveClock * 22.f) * 5.f;
			ShakeX = FMath::Sin(WaveClock * 28.f) * 5.5f;
		}
		BobberTopMesh->SetRelativeLocation(FVector(ShakeX, 0.f, 4.5f + OffsetZ));
		BobberBottomMesh->SetRelativeLocation(FVector(ShakeX, 0.f, -3.5f + OffsetZ));
	}

	if (HookedCatchMesh && HookedCatchMesh->IsVisible() && CasterPrisoner)
	{
		const FVector ToRod = (CasterPrisoner->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		const float TailWiggle = FMath::Sin(WaveClock * 18.f) * 26.f;
		HookedCatchMesh->SetWorldRotation(FRotator(0.f, ToRod.Rotation().Yaw + TailWiggle, FMath::Sin(WaveClock * 12.f) * 16.f));
	}

	if (!HasAuthority())
	{
		// F4-06: the caster's own client reels locally and tells the server
		if (IsCasterLocalHere() && (bPredictedReeling || BobberState == EFishingBobberState::Reeling))
		{
			if (!bPredictedReeling)
			{
				BeginLocalReel();
			}
			StepReelSim(DeltaTime, bLocalReelHeld, ReelSpeed, ReelProgress, EscapeDanger);
			ReportClock += DeltaTime;
			if (ReportClock >= 1.f / 15.f)
			{
				ReportClock = 0.f;
				Server_ReportReel(ReelSpeed, ReelProgress, EscapeDanger, bLocalReelHeld);
			}
		}
		return;
	}

	if (!CasterPrisoner || FVector::Dist(CasterPrisoner->GetActorLocation(), GetActorLocation()) > 3000.f)
	{
		if (CasterPrisoner)
		{
			CasterPrisoner->ClearActiveBobber(this);
		}
		Destroy();
		return;
	}

	if (BobberState == EFishingBobberState::Flying)
	{
		const FVector PrevLoc = GetActorLocation();
		Velocity.Z -= 980.f * DeltaTime;
		const FVector NextLoc = PrevLoc + Velocity * DeltaTime;

		// Co-op Teammate Hook Yank
		if (GetWorld())
		{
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
					CasterPrisoner->ClearActiveBobber(this);
					Destroy();
					return;
				}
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
			StateTimer = 0.f;
			Multicast_PlayFishingSFX(0, GetActorLocation());
			return;
		}

		// Solid ground hit
		FHitResult Hit;
		FCollisionQueryParams Params;
		Params.AddIgnoredActor(this);
		Params.AddIgnoredActor(CasterPrisoner);
		if (GetWorld() && GetWorld()->LineTraceSingleByChannel(Hit, PrevLoc, NextLoc, ECC_Visibility, Params))
		{
			SetActorLocation(Hit.ImpactPoint + FVector(0.f, 0.f, 6.f));
			Velocity = FVector::ZeroVector;
			BobberState = EFishingBobberState::LandedOnGround;
			StateTimer = 0.f;
			return;
		}

		SetActorLocation(NextLoc);
	}
	else if (BobberState == EFishingBobberState::Floating)
	{
		StateTimer += DeltaTime;
		if (StateTimer >= BiteWaitDuration)
		{
			// Roll sea catch: 42% Mackerel, 32% Snapper, 16% YellowBoot, 10% GoldNecklace
			const float R = FMath::FRand();
			if (R < 0.42f)      RolledCatchType = ESeaCatchType::Mackerel;
			else if (R < 0.74f) RolledCatchType = ESeaCatchType::Snapper;
			else if (R < 0.90f) RolledCatchType = ESeaCatchType::YellowBoot;
			else                RolledCatchType = ESeaCatchType::GoldNecklace;

			// F4-06: the fish bites; the angler has BiteWindowSeconds to press the reel
			WaterHookLoc = GetActorLocation();
			BiteStartTime = GetWorld()->GetTimeSeconds();
			bIsReelHeld = false;
			BobberState = EFishingBobberState::Biting;
			RefreshHookedCatchVisual();
			Multicast_PlayFishingSFX(1, WaterHookLoc);
		}
	}
	else if (BobberState == EFishingBobberState::Biting)
	{
		if (GetWorld()->GetTimeSeconds() - BiteStartTime > BiteWindowSeconds + GetRemoteAllowance())
		{
			ServerFishTookBait();
			return;
		}
	}
	else if (BobberState == EFishingBobberState::Reeling)
	{
		if (IsCasterLocalHere())
		{
			StepReelSim(DeltaTime, bIsReelHeld, ReelSpeed, ReelProgress, EscapeDanger);
		}
		else if (GetWorld()->GetTimeSeconds() - LastReelReportTime > 3.0)
		{
			EscapeDanger = 1.f; // the caster's client stopped reporting: the line goes slack
		}

		// Physically drag bobber + hooked 3D catch across water surface toward the caster's rod!
		const FVector RodTip = CasterPrisoner->GetFishingRodTipWorldLocation();
		FVector PullEnd(RodTip.X, RodTip.Y, WaterSurfaceZ + 4.f);
		const FVector PullDir = (PullEnd - WaterHookLoc).GetSafeNormal2D();
		const FVector SideVec(-PullDir.Y, PullDir.X, 0.f);
		FVector PulledPos = FMath::Lerp(WaterHookLoc, PullEnd, ReelProgress);
		PulledPos.Z = FMath::Lerp(WaterSurfaceZ, RodTip.Z - 35.f, FMath::Max(0.f, (ReelProgress - 0.75f) / 0.25f));
		PulledPos += SideVec * (FMath::Sin(WaveClock * 9.f) * 28.f * (1.f - ReelProgress));
		SetActorLocation(PulledPos);

		if (EscapeDanger >= 1.f)
		{
			Multicast_PlayFishingSFX(0, GetActorLocation());
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
			{
				const TCHAR* Reason = (ReelSpeed > 0.68f)
					? TEXT("BALIK KACTI! (COK HIZLI CEKTIN!)")
					: TEXT("BALIK KACTI! (COK YAVAS CEKTIN!)");
				PC->Client_ShowStatusMessage(FText::FromString(Reason), ENotifySeverity::Warning);
			}
			CasterPrisoner->ClearActiveBobber(this);
			Destroy();
			return;
		}

		if (ReelProgress >= 1.f)
		{
			SpawnShoreCatchAndFinish();
		}
	}
	else if (BobberState == EFishingBobberState::LandedOnGround)
	{
		StateTimer += DeltaTime;
		if (StateTimer >= 1.25f)
		{
			CasterPrisoner->ClearActiveBobber(this);
			Destroy();
		}
	}
}
