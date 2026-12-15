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
	DOREPLIFETIME(AFishingBobber, ReelSpeed);
	DOREPLIFETIME(AFishingBobber, ReelProgress);
	DOREPLIFETIME(AFishingBobber, EscapeDanger);
	DOREPLIFETIME(AFishingBobber, bIsReelHeld);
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
	RefreshHookedCatchVisual();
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
	bIsReelHeld = bHeld;
}

void AFishingBobber::HandleReelInput()
{
	if (!HasAuthority())
	{
		return;
	}

	if (BobberState == EFishingBobberState::Reeling || BobberState == EFishingBobberState::Biting)
	{
		bIsReelHeld = true;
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
	if (GetWorld()->LineTraceSingleByChannel(ShoreHit, FrontStart, FrontEnd, ECC_Visibility, Params) && ShoreHit.ImpactPoint.Z > WaterSurfaceZ + 8.f)
	{
		ShoreTarget = ShoreHit.ImpactPoint + FVector(0.f, 0.f, 8.f);
	}
	else if (GetWorld()->LineTraceSingleByChannel(ShoreHit, CasterLoc + FVector(0.f, 0.f, 80.f), CasterLoc - FVector(0.f, 0.f, 160.f), ECC_Visibility, Params) && ShoreHit.ImpactPoint.Z > WaterSurfaceZ + 4.f)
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

		// Ocean water hit
		if (NextLoc.Z <= WaterSurfaceZ)
		{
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

			WaterHookLoc = GetActorLocation();
			ReelSpeed = 0.48f; // Start gracefully inside sweet spot so player has reaction time!
			ReelProgress = 0.f;
			EscapeDanger = 0.f;
			bIsReelHeld = false;
			BobberState = EFishingBobberState::Reeling;
			RefreshHookedCatchVisual();
			Multicast_PlayFishingSFX(1, WaterHookLoc);
		}
	}
	else if (BobberState == EFishingBobberState::Reeling)
	{
		// Update reel tension/speed from Left Click hold vs release
		if (bIsReelHeld)
		{
			ReelSpeed = FMath::Clamp(ReelSpeed + DeltaTime * 0.85f, 0.f, 1.f);
		}
		else
		{
			ReelSpeed = FMath::Clamp(ReelSpeed - DeltaTime * 0.68f, 0.f, 1.f);
		}

		// Evaluate speed zone: Sweet Spot = [0.32 .. 0.68]
		if (ReelSpeed >= 0.32f && ReelSpeed <= 0.68f)
		{
			EscapeDanger = FMath::Max(0.f, EscapeDanger - DeltaTime * 0.45f);
			ReelProgress = FMath::Min(1.f, ReelProgress + DeltaTime * 0.27f); // ~3.7s steady reeling
		}
		else if (ReelSpeed < 0.32f)
		{
			EscapeDanger += DeltaTime * 0.30f;
			ReelProgress = FMath::Max(0.f, ReelProgress - DeltaTime * 0.04f);
		}
		else
		{
			EscapeDanger += DeltaTime * 0.38f;
			ReelProgress = FMath::Min(0.94f, ReelProgress + DeltaTime * 0.08f);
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
