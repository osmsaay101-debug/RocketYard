#include "WorkStations/FishingBobber.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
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
	PrimaryActorTick.bCanEverTick = true;

	BobberRoot = CreateDefaultSubobject<USceneComponent>(TEXT("BobberRoot"));
	SetRootComponent(BobberRoot);

	// Classic red-and-cream Hurda-Pop fishing bobber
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

	// Expanding white water splash ring around bobber
	SplashRingMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SplashRingMesh"));
	SplashRingMesh->SetupAttachment(BobberRoot);
	SplashRingMesh->SetRelativeLocation(FVector(0.f, 0.f, 0.f));
	SplashRingMesh->SetRelativeScale3D(FVector(0.35f, 0.35f, 0.015f));
	SplashRingMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SplashRingMesh->SetCastShadow(false);
	SplashRingMesh->SetVisibility(false);

	// Visible stretched fishing line from rod tip to bobber
	FishingLineMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FishingLineMesh"));
	FishingLineMesh->SetupAttachment(BobberRoot);
	FishingLineMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FishingLineMesh->SetCastShadow(false);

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
}

void AFishingBobber::BeginPlay()
{
	Super::BeginPlay();

	// Apply Hurda-Pop matte colors (Faded Red top, Cream White bottom, Foam White ring, Grey-White line)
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

	SetLifeSpan(45.f);
}

void AFishingBobber::LaunchFromCaster(ACH_Prisoner* InCaster, const FVector& InitialVelocity)
{
	CasterPrisoner = InCaster;
	Velocity = InitialVelocity;
	BobberState = EFishingBobberState::Flying;
	StateTimer = 0.f;
	BiteWaitDuration = FMath::FRandRange(2.8f, 6.2f);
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
	// Default UE cylinder is 100cm tall, 100cm wide -> scale Z = Dist/100, XY = 0.006 (~6mm visible line)
	FishingLineMesh->SetWorldScale3D(FVector(0.006f, 0.006f, Dist / 100.f));
}

void AFishingBobber::HandleReelInput()
{
	if (!HasAuthority())
	{
		return;
	}

	if (BobberState == EFishingBobberState::Biting)
	{
		PullsRemaining = FMath::Max(0, PullsRemaining - 1);
		if (PullsRemaining <= 0)
		{
			AwardCatchAndFinish();
		}
		else
		{
			// Big catch tug-of-war! Extend escape window and notify player
			BiteEscapeTimer = 1.6f;
			Multicast_PlayFishingSFX(0, GetActorLocation());
			if (CasterPrisoner)
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
				{
					const int32 DonePulls = RequiredPulls - PullsRemaining;
					PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("BUYUK BALIK! Cekmeye devam et! (%d/%d)"), DonePulls, RequiredPulls)));
				}
			}
		}
		return;
	}

	// Reeling back while floating, flying, or on ground cancels cleanly
	if (CasterPrisoner)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Olta geri cekildi.")));
		}
		CasterPrisoner->ClearActiveBobber(this);
	}
	Destroy();
}

void AFishingBobber::AwardCatchAndFinish()
{
	if (!HasAuthority() || !CasterPrisoner)
	{
		Destroy();
		return;
	}

	Multicast_PlayFishingSFX(2, GetActorLocation());

	UCOMP_PrisonerStash* Stash = CasterPrisoner->GetStashComponent();
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController());

	if (Stash)
	{
		const float Roll = FMath::FRand();
		if (bIsBigCatch)
		{
			// Big catch: 55% Giant Golden Fish (+2 Fish), 45% Smuggled Underwater Contraband!
			if (Roll < 0.55f)
			{
				FInventoryItemData BigFish;
				BigFish.ItemId = FName(TEXT("Fish"));
				BigFish.DisplayName = FText::FromString(TEXT("Dev Altin Balik"));
				BigFish.Quantity = 2;
				BigFish.QuotaValue = 1;
				Stash->AddLegalItem(BigFish);
				if (PC)
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("DEV ALTIN BALIK TUTTUN! (+2 Balik -> Sepet)")));
				}
			}
			else
			{
				const bool bIsWatch = FMath::RandBool();
				FInventoryItemData Loot;
				Loot.ItemId = bIsWatch ? FName(TEXT("SunkenGoldWatch")) : FName(TEXT("SmugglerCasket"));
				Loot.DisplayName = FText::FromString(bIsWatch ? TEXT("Batik Altin Saat") : TEXT("Batik Kacak Kasa"));
				Loot.Quantity = 1;
				Loot.QuotaValue = 0;
				Loot.Category = EItemCategory::Contraband;
				Loot.BaseValue = bIsWatch ? 220 : 340;
				Stash->AddContrabandItem(Loot);
				if (PC)
				{
					PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
						TEXT("KACAK GANIMET! %s Gizli Zulaya alindi! (Gece teknesine sat!)"),
						*Loot.DisplayName.ToString())));
				}
			}
		}
		else
		{
			// Normal catch: 78% Fresh Fish (+1 Fish), 22% Comedic Junk (Old Boot / Rusty Can)!
			if (Roll < 0.78f)
			{
				FInventoryItemData Fish;
				Fish.ItemId = FName(TEXT("Fish"));
				Fish.DisplayName = FText::FromString(TEXT("Balik"));
				Fish.Quantity = 1;
				Fish.QuotaValue = 1;
				Stash->AddLegalItem(Fish);

				int32 TotalLegal = 0;
				for (const FInventoryItemData& Entry : Stash->LegalBasket)
				{
					TotalLegal += FMath::Max(1, Entry.Quantity);
				}
				if (PC)
				{
					PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+1 Balik tutuldu! (Sepet: %d)"), TotalLegal)));
				}
			}
			else
			{
				const bool bIsBoot = FMath::RandBool();
				if (PC)
				{
					PC->Client_ShowStatusMessage(FText::FromString(bIsBoot
						? TEXT("Eski yirtik cizme cikti... (Geri attin!)")
						: TEXT("Pasli konserve kutusu cikti... (Isine yaramaz!)")));
				}
			}
		}
	}

	CasterPrisoner->ClearActiveBobber(this);
	Destroy();
}

void AFishingBobber::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	WaveClock += DeltaTime;
	UpdateFishingLineVisual();

	// Animate expanding water splash ring on all clients
	if (SplashRingMesh)
	{
		if (BobberState == EFishingBobberState::Biting)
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

	// Visual bobbing / biting plunge on meshes
	if (BobberTopMesh && BobberBottomMesh)
	{
		float OffsetZ = 0.f;
		float ShakeX = 0.f;
		if (BobberState == EFishingBobberState::Floating)
		{
			OffsetZ = FMath::Sin(WaveClock * 3.2f) * 3.5f;
		}
		else if (BobberState == EFishingBobberState::Biting)
		{
			OffsetZ = -12.f + FMath::Sin(WaveClock * 24.f) * 5.f;
			ShakeX = FMath::Sin(WaveClock * 32.f) * 4.5f;
		}
		BobberTopMesh->SetRelativeLocation(FVector(ShakeX, 0.f, 4.5f + OffsetZ));
		BobberBottomMesh->SetRelativeLocation(FVector(ShakeX, 0.f, -3.5f + OffsetZ));
	}

	if (!HasAuthority())
	{
		return;
	}

	// Auto-cancel if caster died or walked too far (> 28m)
	if (!CasterPrisoner || FVector::Dist(CasterPrisoner->GetActorLocation(), GetActorLocation()) > 2800.f)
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

		// 1) Co-op Troll (Secenek C): Check if hook hits another prisoner in flight!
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
					PullDir = PullDir.GetSafeNormal();
					Target->LaunchCharacter(PullDir * 520.f + FVector(0.f, 0.f, 250.f), true, true);

					Multicast_PlayFishingSFX(2, TargetCenter);
					if (APC_PrisonerController* CasterPC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
					{
						CasterPC->Client_ShowStatusMessage(FText::FromString(TEXT("Oltayi arkadasina taktin! Kendine cekiyorsun!")));
					}
					if (APC_PrisonerController* VictimPC = Cast<APC_PrisonerController>(Target->GetController()))
					{
						VictimPC->Client_ShowStatusMessage(FText::FromString(TEXT("Biri seni oltayla cekti!")));
					}
					CasterPrisoner->ClearActiveBobber(this);
					Destroy();
					return;
				}
			}
		}

		// 2) Check ocean water surface hit (Z <= WaterSurfaceZ)
		if (NextLoc.Z <= WaterSurfaceZ)
		{
			SetActorLocation(FVector(NextLoc.X, NextLoc.Y, WaterSurfaceZ));
			Velocity = FVector::ZeroVector;
			BobberState = EFishingBobberState::Floating;
			StateTimer = 0.f;
			Multicast_PlayFishingSFX(0, GetActorLocation());
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Olta suya dustu... Balik bekleniyor...")));
			}
			return;
		}

		// 3) Check solid ground/pier collision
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
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Olta karaya dustu! Denize dogru at.")));
			}
			return;
		}

		SetActorLocation(NextLoc);
	}
	else if (BobberState == EFishingBobberState::Floating)
	{
		StateTimer += DeltaTime;
		if (StateTimer >= BiteWaitDuration)
		{
			BobberState = EFishingBobberState::Biting;
			bIsBigCatch = (FMath::FRand() < 0.33f);
			RequiredPulls = bIsBigCatch ? 3 : 1;
			PullsRemaining = RequiredPulls;
			BiteEscapeTimer = bIsBigCatch ? 3.5f : 3.0f;

			Multicast_PlayFishingSFX(1, GetActorLocation());
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(bIsBigCatch
					? TEXT("BUYUK BIR SEY VURDU! [SOL TIK] ile hizli cek!")
					: TEXT("BALIK VURDU! [SOL TIK] ile cek!")));
			}
		}
	}
	else if (BobberState == EFishingBobberState::Biting)
	{
		BiteEscapeTimer -= DeltaTime;
		if (BiteEscapeTimer <= 0.f)
		{
			// Fish escaped — go back to floating so player can keep fishing without recasting!
			BobberState = EFishingBobberState::Floating;
			StateTimer = 0.f;
			BiteWaitDuration = FMath::FRandRange(2.8f, 5.8f);
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(CasterPrisoner->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balik kacti! Tekrar bekle...")));
			}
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
