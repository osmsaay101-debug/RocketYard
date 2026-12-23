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
	// F4-06: the caster's own client runs the reel itself, so it does not get these back from the server
	DOREPLIFETIME_CONDITION(AFishingBobber, ReelSpeed, COND_SkipOwner);
	DOREPLIFETIME_CONDITION(AFishingBobber, ReelProgress, COND_SkipOwner);
	DOREPLIFETIME_CONDITION(AFishingBobber, EscapeDanger, COND_SkipOwner);
	DOREPLIFETIME_CONDITION(AFishingBobber, bIsReelHeld, COND_SkipOwner);
	// G-15: the fish's pull and the line's tension are the server's alone, everyone gets them
	DOREPLIFETIME(AFishingBobber, FishPull);
	DOREPLIFETIME(AFishingBobber, LineTension);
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

float AFishingBobber::CounterFor(float Pull, float OffsetDeg, float FullDeg)
{
	if (FMath::Abs(Pull) < 0.15f)
	{
		return 1.f;
	}
	return FMath::Clamp(-OffsetDeg * (Pull >= 0.f ? 1.f : -1.f) / FMath::Max(1.f, FullDeg), 0.f, 1.f);
}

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

ESeaCatchType AFishingBobber::CatchForRoll(float Roll, int32 RodLevel)
{
	const float Rare = GetRareChanceAt(RodLevel);
	if (Roll < Rare)
	{
		return ESeaCatchType::GoldNecklace;
	}
	const float Rest = (Roll - Rare) / FMath::Max(1.f - Rare, KINDA_SMALL_NUMBER) * 90.f;
	return Rest < 42.f ? ESeaCatchType::Mackerel : Rest < 74.f ? ESeaCatchType::Snapper : ESeaCatchType::YellowBoot;
}

float AFishingBobber::FightProgressScale(float Counter) const
{
	return (1.f - 0.55f * FMath::Abs(FishPull) * (1.f - Counter)) * UCOMP_PrisonerTools::GetReelPace(GetRodLevel());
}

void AFishingBobber::StepReelSim(float Dt, bool bHeld, float& Speed, float& Progress, float& Danger, float ProgressScale, float BandHalf)
{
	Speed = FMath::Clamp(Speed + (bHeld ? 0.85f : -0.68f) * Dt, 0.f, 1.f);

	if (FMath::Abs(Speed - 0.5f) <= BandHalf)
	{
		Danger = FMath::Max(0.f, Danger - Dt * 0.45f);
		Progress = FMath::Min(1.f, Progress + Dt * ReelPerSecond * ProgressScale);
	}
	else if (Speed < 0.5f)
	{
		Danger += Dt * 0.30f;
		Progress = FMath::Max(0.f, Progress - Dt * 0.04f);
	}
	else
	{
		Danger += Dt * 0.38f;
		Progress = FMath::Min(0.94f, Progress + Dt * 0.08f * ProgressScale);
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
	FishPull = 0.f;
	if (GetWorld()->GetTimeSeconds() >= ForcedPullUntil)
	{
		PullTarget = 0.f;
		PullClock = 0.8f; // a breath before the first surge
		bSurging = false;
	}
	LineTension = ServerMaxTension = ServerCounter = 0.f;
	PullHistory.Reset();
	ShadowSpeed = 0.48f;
	ShadowProgress = ShadowDanger = ServerBestProgress = 0.f;
	bServerHeldIntent = true;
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
	// The reaction time it claims can only make it miss: the window is timed on the server clock (plus the round trip).
	if (!IsValid(CasterPrisoner) || CasterPrisoner->IsTased() || bServerFinished)
	{
		return;
	}
	ServerTryStartReeling(true, ClientReactionSeconds);
}

void AFishingBobber::Server_ReportReel_Implementation(float InSpeed, float InProgress, float InDanger, bool bHeld)
{
	// Who: only the caster's connection (owner). How often: any rate, it gains nothing, because the progress the
	// server accepts is capped by how long it has itself been reeling (the best possible play with the rod the server knows).
	if (BobberState != EFishingBobberState::Reeling || bServerFinished || IsCasterLocalHere() || !GetWorld() || !IsValid(CasterPrisoner) || CasterPrisoner->IsTased()
		|| !FMath::IsFinite(InSpeed) || !FMath::IsFinite(InProgress) || !FMath::IsFinite(InDanger))
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	// How often: a budget of 40 reports a second (the client sends 15), a burst of 6
	ReportBudget = FMath::Min(6.f, ReportBudget + static_cast<float>(Now - LastBudgetTime) * 40.f);
	LastBudgetTime = Now;
	if (ReportBudget < 1.f)
	{
		return;
	}
	ReportBudget -= 1.f;
	// G-15: no more than the best play could have reeled with the fight the server saw (an uncountered pull slows it)
	const float MaxProgress = FMath::Min(1.f, ServerBestProgress + ReelPerSecond * UCOMP_PrisonerTools::GetReelPace(GetRodLevel()) * GetRemoteAllowance() + 0.03f);
	if (InProgress > MaxProgress + KINDA_SMALL_NUMBER)
	{
		++ClampedReelReports;
	}
	ReelProgress = FMath::Clamp(InProgress, 0.f, MaxProgress);
	ReelSpeed = FMath::Clamp(InSpeed, 0.f, 1.f);
	// the danger is never below what the server's own shadow of this reel says (a little slack for the network)
	EscapeDanger = FMath::Clamp(FMath::Max(InDanger, ShadowDanger - 0.1f), 0.f, 1.f);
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
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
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
	else if (SfxType == 3)
	{
		// G-15: the line snapped
		SplashRingAlpha = 1.f;
		URYTactileFX::Sound(this, LineSnapSound, ERYProcSfx::Crack, Location, 0.8f, 1.6f);
		URYTactileFX::Burst(this, Location, FVector::UpVector, FRYBurstParams::Splash(16), ReelSplashNiagara);
		if (CasterPrisoner && CasterPrisoner->IsLocallyControlled())
		{
			URYTactileFX::Kick(CasterPrisoner, 0.6f);
		}
		SoundToPlay = nullptr;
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
		for (UStaticMeshComponent* S : LineSegs)
		{
			if (S) { S->SetVisibility(false); }
		}
		return;
	}

	// G-15: a line in pieces, so it can sag when slack and bow to the side the fish pulls (cosmetic machines only)
	constexpr int32 NumSeg = 10;
	const bool bBend = URYTactileFX::ShowsCosmetics(this);
	if (bBend && LineSegs.Num() < NumSeg - 1)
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

	const bool bFight = BobberState == EFishingBobberState::Reeling;
	const FVector Dir = Delta / Dist;
	FVector Right = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();
	if (Right.IsNearlyZero())
	{
		Right = FVector::RightVector;
	}
	const float Tight = bFight ? FMath::Max(LineTension, 0.25f) : 0.f;
	const float Sag = Dist * (BobberState == EFishingBobberState::Flying ? 0.02f : 0.09f) * (1.f - Tight);
	const float Bow = bFight ? FishPull * Dist * 0.16f * (0.35f + 0.65f * LineTension) : 0.f;
	const FVector Mid = 0.5f * (RodTip + BobberLoc);
	const FVector Ctrl = Mid - FVector(0.f, 0.f, Sag * 2.f) + Right * (Bow * 2.f);
	LocalLineBowCm = FMath::Abs(Bow);

	auto Curve = [&](float T)
	{
		const float U = 1.f - T;
		return RodTip * (U * U) + Ctrl * (2.f * U * T) + BobberLoc * (T * T);
	};
	const int32 Count = bBend ? NumSeg : 1;
	// Fit any piece mesh: its bounds give the length along Z and the thickness (the stand-in cylinder is 100 x 100 cm)
	FVector PieceSize(100.f);
	if (const UStaticMesh* PieceMesh = FishingLineMesh->GetStaticMesh())
	{
		PieceSize = PieceMesh->GetBoundingBox().GetSize().ComponentMax(FVector(0.01f));
	}
	const float Thick = 0.6f / FMath::Max(PieceSize.X, PieceSize.Y);
	for (int32 i = 0; i < NumSeg; ++i)
	{
		UStaticMeshComponent* S = i == 0 ? FishingLineMesh.Get() : (LineSegs.IsValidIndex(i - 1) ? LineSegs[i - 1].Get() : nullptr);
		if (!S)
		{
			continue;
		}
		if (i >= Count)
		{
			S->SetVisibility(false);
			continue;
		}
		const FVector A = Count == 1 ? RodTip : Curve(static_cast<float>(i) / Count);
		const FVector B = Count == 1 ? BobberLoc : Curve(static_cast<float>(i + 1) / Count);
		const FVector D = B - A;
		const float Len = D.Size();
		S->SetVisibility(Len > 0.5f);
		S->SetWorldLocation(0.5f * (A + B));
		S->SetWorldRotation(FRotationMatrix::MakeFromZ(D.GetSafeNormal()).Rotator());
		S->SetWorldScale3D(FVector(Thick, Thick, (Len + 0.4f) / PieceSize.Z));
	}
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
	bServerHeldIntent = bHeld;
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

	ServerFinishSoon();
}

void AFishingBobber::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (IsHidden() || bServerFinished)
	{
		return; // finished: it only lives on so its last effect reaches everyone
	}

	WaveClock += DeltaTime;
	const bool bShow = URYTactileFX::ShowsCosmetics(this);
	if (bShow)
	{
		UpdateFishingLineVisual();
		UpdateFightFx(DeltaTime);
	}

	if (bShow && SplashRingMesh)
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

	if (bShow && BobberTopMesh && BobberBottomMesh)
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

	if (bShow && HookedCatchMesh && HookedCatchMesh->IsVisible() && IsValid(CasterPrisoner))
	{
		const FVector ToRod = (CasterPrisoner->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		const float TailWiggle = FMath::Sin(WaveClock * 18.f) * 26.f;
		// G-15: it points to the side it pulls
		HookedCatchMesh->SetWorldRotation(FRotator(0.f, ToRod.Rotation().Yaw + TailWiggle - FishPull * 45.f, FMath::Sin(WaveClock * 12.f) * 16.f));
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
			// G-15: the same fight rule as the server, from this machine's own aim and the replicated pull
			const float LocalCounter = CounterFor(FishPull, FMath::FindDeltaAngleDegrees(GetLineYaw(), CasterPrisoner->GetControlRotation().Yaw), PullCounterDegrees);
			StepReelSim(DeltaTime, bLocalReelHeld, ReelSpeed, ReelProgress, EscapeDanger, FightProgressScale(LocalCounter), GetBandHalfAt(GetRodLevel()));
			ReportClock += DeltaTime;
			if (ReportClock >= 1.f / 15.f)
			{
				ReportClock = 0.f;
				Server_ReportReel(ReelSpeed, ReelProgress, EscapeDanger, bLocalReelHeld);
			}
		}
		return;
	}

	if (bServerFinished)
	{
		return;
	}
	if (!IsValid(CasterPrisoner) || !CasterPrisoner->GetController() || CasterPrisoner->IsTased()
		|| FVector::Dist(CasterPrisoner->GetActorLocation(), GetActorLocation()) > 3000.f)
	{
		if (IsValid(CasterPrisoner))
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
					ServerFinishSoon();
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
			// 42% mackerel, 32% snapper, 16% boot, 10% necklace with a first-level rod
			RolledCatchType = CatchForRoll(FMath::FRand(), GetRodLevel());
			if (ForcedCatchType >= 0)
			{
				RolledCatchType = static_cast<ESeaCatchType>(FMath::Clamp(ForcedCatchType, 0, 3));
			}

			// F4-06: the fish bites; the angler has BiteWindowSeconds to press the reel
			WaterHookLoc = GetActorLocation();
			BiteStartTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
			bIsReelHeld = false;
			BobberState = EFishingBobberState::Biting;
			RefreshHookedCatchVisual();
			Multicast_PlayFishingSFX(1, WaterHookLoc);
		}
	}
	else if (BobberState == EFishingBobberState::Biting)
	{
		if (GetWorld() && GetWorld()->GetTimeSeconds() - BiteStartTime > BiteWindowSeconds + GetRemoteAllowance())
		{
			ServerFishTookBait();
			return;
		}
	}
	else if (BobberState == EFishingBobberState::Reeling)
	{
		if (IsCasterLocalHere())
		{
			StepReelSim(DeltaTime, bIsReelHeld, ReelSpeed, ReelProgress, EscapeDanger, FightProgressScale(ServerCounter), GetBandHalfAt(GetRodLevel()));
		}
		else
		{
			// G-15: the server runs the same reel from the remote caster's reliable button state and judges the escape itself
			StepReelSim(DeltaTime, bServerHeldIntent, ShadowSpeed, ShadowProgress, ShadowDanger, FightProgressScale(ServerCounter), GetBandHalfAt(GetRodLevel()));
			if (ShadowDanger >= 1.1f || GetWorld()->GetTimeSeconds() - LastReelReportTime > 3.0)
			{
				EscapeDanger = 1.f; // out of the band too long by the server's own count, or the caster stopped reporting
			}
		}
		ServerBestProgress = FMath::Min(1.f, ServerBestProgress + DeltaTime * ReelPerSecond * FightProgressScale(ServerCounter));

		ServerStepPull(DeltaTime);

		// Physically drag bobber + hooked 3D catch across water surface toward the caster's rod!
		const FVector RodTip = CasterPrisoner->GetFishingRodTipWorldLocation();
		FVector PullEnd(RodTip.X, RodTip.Y, WaterSurfaceZ + 4.f);
		const FVector PullDir = (PullEnd - WaterHookLoc).GetSafeNormal2D();
		const FVector SideVec(-PullDir.Y, PullDir.X, 0.f);
		FVector PulledPos = FMath::Lerp(WaterHookLoc, PullEnd, ReelProgress);
		PulledPos.Z = FMath::Lerp(WaterSurfaceZ, RodTip.Z - 35.f, FMath::Max(0.f, (ReelProgress - 0.75f) / 0.25f));
		// G-15: the fish drags the bobber to the side it pulls (Right = the angler's right, looking down the line)
		const FVector LineRight(PullDir.Y, -PullDir.X, 0.f);
		PulledPos += SideVec * (FMath::Sin(WaveClock * 9.f) * 12.f * (1.f - ReelProgress));
		PulledPos += LineRight * FishPull * 85.f * (1.f - ReelProgress * 0.8f);
		SetActorLocation(PulledPos);

		if (EscapeDanger >= 1.f)
		{
			Multicast_PlayFishingSFX(0, GetActorLocation());
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
			{
				const TCHAR* Reason = (ReelSpeed > 0.5f)
					? TEXT("BALIK KACTI! (COK HIZLI CEKTIN!)")
					: TEXT("BALIK KACTI! (COK YAVAS CEKTIN!)");
				PC->Client_ShowStatusMessage(FText::FromString(Reason), ENotifySeverity::Warning);
			}
			ServerFinishSoon();
			return;
		}

		if (LineTension >= 1.f)
		{
			ServerSnapLine();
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

// =====================================================================================================================
// G-15: the fish fights back. The server simulates the pull and judges the counter with its own view of the aim.
// =====================================================================================================================

float AFishingBobber::GetLineYaw() const
{
	if (!CasterPrisoner)
	{
		return GetActorRotation().Yaw;
	}
	return (GetActorLocation() - CasterPrisoner->GetActorLocation()).GetSafeNormal2D().Rotation().Yaw;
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
	PullTarget = FMath::Clamp(Pull, -1.f, 1.f);
	ForcedPullUntil = GetWorld()->GetTimeSeconds() + FMath::Max(0.f, Seconds);
	bSurging = true;
	PullClock = Seconds;
}

float AFishingBobber::PullAt(double Time) const
{
	// the pull as it was at Time (the newest one recorded at or before it)
	float Out = FishPull;
	for (int32 i = PullHistory.Num() - 1; i >= 0; --i)
	{
		Out = PullHistory[i].Y;
		if (PullHistory[i].X <= Time)
		{
			break;
		}
	}
	return Out;
}

void AFishingBobber::ServerStepPull(float Dt)
{
	UWorld* W = GetWorld();
	if (!W || !CasterPrisoner)
	{
		return;
	}
	const double Now = W->GetTimeSeconds();

	// 1) The fish: a surge to one side, a rest, a surge... (a boot or a necklace hardly pulls)
	const float Strength = RolledCatchType == ESeaCatchType::Snapper ? 1.f
		: RolledCatchType == ESeaCatchType::Mackerel ? 0.85f
		: RolledCatchType == ESeaCatchType::YellowBoot ? 0.35f : 0.3f;
	PullClock -= Dt;
	if (PullClock <= 0.f && Now >= ForcedPullUntil)
	{
		bSurging = !bSurging;
		if (bSurging)
		{
			const float Side = (FishPull > 0.2f) ? -1.f : (FishPull < -0.2f ? 1.f : (FMath::RandBool() ? 1.f : -1.f));
			// mostly the other way, sometimes the same way again
			const float Dir = FMath::FRand() < 0.7f ? Side : -Side;
			PullTarget = Dir * Strength * FMath::FRandRange(0.7f, 1.f);
			PullClock = FMath::FRandRange(1.0f, 1.8f);
		}
		else
		{
			PullTarget = 0.f;
			PullClock = FMath::FRandRange(0.6f, 1.2f);
		}
	}
	FishPull = FMath::FInterpConstantTo(FishPull, PullTarget, Dt, 2.6f); // a surge builds up in ~0.4 s
	PullHistory.Add(FVector2D(Now, FishPull));
	while (PullHistory.Num() > 2 && PullHistory[0].X < Now - 1.0)
	{
		PullHistory.RemoveAt(0, 1, EAllowShrinking::No);
	}

	// 2) The counter, judged with the server's own view of where the angler looks. A remote angler saw the pull and
	//    turned against it a round trip late: judge its aim against the pull of that long ago.
	const float Allow = FMath::Min(0.5f, GetRemoteAllowance());
	const float Judged = Allow > 0.f ? PullAt(Now - Allow) : FishPull;
	const float Strong = FMath::Max(FMath::Abs(Judged), FMath::Abs(FishPull) * 0.5f);
	const float AimYaw = CasterPrisoner->GetControlRotation().Yaw;
	const float Offset = FMath::FindDeltaAngleDegrees(GetLineYaw(), AimYaw); // + = looking right of the line
	ServerCounter = Strong < 0.15f ? 1.f : CounterFor(Judged, Offset, PullCounterDegrees);

	// 3) The line: reeling into an uncountered pull tightens it; countering, resting or letting go eases it
	if (bIsReelHeld && Strong >= 0.15f)
	{
		LineTension += Dt * (TensionRisePerSec * Strong * (1.f - ServerCounter) - TensionFallPerSec * 1.2f * ServerCounter);
	}
	else
	{
		LineTension -= Dt * TensionFallPerSec;
	}
	LineTension = FMath::Clamp(LineTension, 0.f, 1.f);
	ServerMaxTension = FMath::Max(ServerMaxTension, LineTension);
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

void AFishingBobber::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// However it goes (destroyed, the level ends, the caster left), the caster never keeps a dead bobber
	if (HasAuthority() && IsValid(CasterPrisoner))
	{
		CasterPrisoner->ClearActiveBobber(this);
	}
	Super::EndPlay(EndPlayReason);
}

void AFishingBobber::ServerSnapLine()
{
	Multicast_PlayFishingSFX(3, GetActorLocation());
	if (APC_PrisonerController* PC = CasterPrisoner ? Cast<APC_PrisonerController>(CasterPrisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("MISINA KOPTU! Balik bir yana cekerken ters yone bak, karsi koy!")), ENotifySeverity::Warning);
	}
	ServerFinishSoon();
}

void AFishingBobber::UpdateFightFx(float Dt)
{
	if (BobberState != EFishingBobberState::Reeling || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const float Pull = FMath::Abs(FishPull);
	// splashes where the fish thrashes, faster while it surges
	SplashClock -= Dt;
	if (SplashClock <= 0.f)
	{
		SplashClock = FMath::Lerp(0.55f, 0.2f, Pull);
		++LocalSplashes;
		FRYBurstParams P = FRYBurstParams::Splash(5 + FMath::RoundToInt(Pull * 8.f));
		const FVector At = GetActorLocation() + FVector(0.f, 0.f, 2.f);
		URYTactileFX::Burst(this, At, FVector::UpVector, P, ReelSplashNiagara);
		if (Pull > 0.5f && LocalSplashes % 3 == 0)
		{
			URYTactileFX::Sound(this, SplashSound, ERYProcSfx::Splash, At, 0.45f + 0.35f * Pull, FMath::FRandRange(0.9f, 1.15f));
		}
	}
	// the line creaks when it is tight
	CreakClock -= Dt;
	if (LineTension > 0.5f && CreakClock <= 0.f && CasterPrisoner)
	{
		CreakClock = FMath::Lerp(0.9f, 0.3f, (LineTension - 0.5f) * 2.f);
		++LocalCreaks;
		URYTactileFX::Sound(this, LineCreakSound, ERYProcSfx::Strain, CasterPrisoner->GetFishingRodTipWorldLocation(),
			0.35f + 0.5f * LineTension, 0.8f + 0.5f * LineTension);
		if (CasterPrisoner->IsLocallyControlled() && LineTension > 0.8f)
		{
			URYTactileFX::Kick(CasterPrisoner, 0.12f);
		}
	}
}
