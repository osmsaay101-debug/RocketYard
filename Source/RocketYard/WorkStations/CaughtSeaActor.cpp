#include "WorkStations/CaughtSeaActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "WorkStations/Tuktuk.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/PlayerState.h"

ACaughtSeaActor::ACaughtSeaActor()
{
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(30.f);
	PrimaryActorTick.bCanEverTick = true;

	CatchMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CatchMesh"));
	SetRootComponent(CatchMesh);
	CatchMesh->SetMobility(EComponentMobility::Movable);
	CatchMesh->SetCollisionProfileName(TEXT("BlockAll"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MackerelFinder(TEXT("/Game/Art/Fishing/SM_Fish_Mackerel.SM_Fish_Mackerel"));
	if (MackerelFinder.Succeeded()) { Mesh_Mackerel = MackerelFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SnapperFinder(TEXT("/Game/Art/Fishing/SM_Fish_Snapper.SM_Fish_Snapper"));
	if (SnapperFinder.Succeeded()) { Mesh_Snapper = SnapperFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BootFinder(TEXT("/Game/Art/Fishing/SM_Catch_YellowBoot.SM_Catch_YellowBoot"));
	if (BootFinder.Succeeded()) { Mesh_YellowBoot = BootFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> NeckFinder(TEXT("/Game/Art/Fishing/SM_Catch_GoldNecklace.SM_Catch_GoldNecklace"));
	if (NeckFinder.Succeeded()) { Mesh_GoldNecklace = NeckFinder.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> CatchSfx(TEXT("/Game/Audio/Environment/SFX_Fish_Catch.SFX_Fish_Catch"));
	if (CatchSfx.Succeeded()) { CatchSound = CatchSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> SplashSfx(TEXT("/Game/Audio/Environment/SC_Fish_Splash.SC_Fish_Splash"));
	if (SplashSfx.Succeeded()) { SplashSound = SplashSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> SlapSfx(TEXT("/Game/Audio/Environment/SC_Mole_Whack.SC_Mole_Whack"));
	if (SlapSfx.Succeeded()) { SlapSound = SlapSfx.Object; }
}

void ACaughtSeaActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaughtSeaActor, CatchType);
	DOREPLIFETIME(ACaughtSeaActor, CatchState);
	DOREPLIFETIME(ACaughtSeaActor, SlapsRemaining);
	DOREPLIFETIME(ACaughtSeaActor, HoldingPrisoner);
}

void ACaughtSeaActor::BeginPlay()
{
	Super::BeginPlay();
	RefreshMeshAndCollision();
	SetLifeSpan(60.f);
}

void ACaughtSeaActor::InitCatch(ESeaCatchType InType, const FVector& InLaunchStart, const FVector& InShoreTarget, const FVector& InSeaReturnLoc, float InWaterZ, ACH_Prisoner* InOriginalCaster)
{
	CatchType = InType;
	LaunchStartLoc = InLaunchStart;
	ShoreTargetLoc = InShoreTarget;
	SeaReturnLoc = InSeaReturnLoc;
	WaterSurfaceZ = InWaterZ;
	OriginalCaster = InOriginalCaster;
	CatchState = ECaughtSeaState::FlyingToShore;
	SlapsRemaining = IsLivingFish() ? 2 : 0;
	FlightAlpha = 0.f;
	FlopTotalTime = 0.f;

	SetActorLocation(LaunchStartLoc);
	RefreshMeshAndCollision();
}

FVector ACaughtSeaActor::ShoreSpot(const ACH_Prisoner& Angler, int32 Index, const AActor* Ignore)
{
	const UWorld* World = Angler.GetWorld();
	const FVector Feet = Angler.GetActorLocation();
	const FVector Ahead = Angler.GetActorForwardVector().GetSafeNormal2D();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShoreSpot), false, &Angler);
	Params.AddIgnoredActor(Ignore);
	FHitResult Hit;

	FVector First = Feet + Ahead * 85.f - FVector(0.f, 0.f, 75.f);
	const FVector Front = Feet + Ahead * 105.f;
	if (World->LineTraceSingleByChannel(Hit, Front + FVector(0.f, 0.f, 120.f), Front - FVector(0.f, 0.f, 180.f), ECC_Visibility, Params)
		&& !USeaWaterLibrary::IsPointInWater(&Angler, Hit.ImpactPoint - FVector(0.f, 0.f, 8.f)))
	{
		First = Hit.ImpactPoint + FVector(0.f, 0.f, 8.f);
	}
	else if (World->LineTraceSingleByChannel(Hit, Feet + FVector(0.f, 0.f, 80.f), Feet - FVector(0.f, 0.f, 160.f), ECC_Visibility, Params)
		&& !USeaWaterLibrary::IsPointInWater(&Angler, Hit.ImpactPoint - FVector(0.f, 0.f, 4.f)))
	{
		First = Hit.ImpactPoint + Ahead * 28.f + FVector(0.f, 0.f, 8.f);
	}
	if (Index <= 0)
	{
		return First;
	}
	const float Turn = 30.f * ((Index + 1) / 2) * (Index % 2 ? 1.f : -1.f);
	const FVector Spot = Feet + Ahead.RotateAngleAxis(Turn, FVector::UpVector) * (Index % 2 ? 112.f : 98.f);
	return World->LineTraceSingleByChannel(Hit, Spot + FVector(0.f, 0.f, 120.f), Spot - FVector(0.f, 0.f, 180.f), ECC_Visibility, Params)
			&& FMath::Abs(Hit.ImpactPoint.Z - (First.Z - 8.f)) < 70.f && !USeaWaterLibrary::IsPointInWater(&Angler, Hit.ImpactPoint - FVector(0.f, 0.f, 8.f))
		? Hit.ImpactPoint + FVector(0.f, 0.f, 8.f) : First;
}

void ACaughtSeaActor::SetPlaceInCatch(int32 Index, int32 NumFish)
{
	StillFor = FMath::Max(0, Index) * StillSecondsEach;
	FishToTell = Index == 0 ? NumFish : 0;
}

void ACaughtSeaActor::OnRep_CatchVisuals()
{
	RefreshMeshAndCollision();
	if (CatchState != ECaughtSeaState::HeldInHand && GetAttachParentActor())
	{
		DetachFromActor(FDetachmentTransformRules::KeepWorldTransform); // let go on this machine too
	}

	if (CatchState == ECaughtSeaState::HeldInHand && HoldingPrisoner)
	{
		HoldingPrisoner->AttachCatchMeshToView(this);
	}
}

void ACaughtSeaActor::RefreshMeshAndCollision()
{
	if (!CatchMesh)
	{
		return;
	}

	UStaticMesh* DesiredMesh = nullptr;
	FVector DesiredScale = FVector::OneVector;

	switch (CatchType)
	{
	case ESeaCatchType::Mackerel:
		DesiredMesh = Mesh_Mackerel;
		DesiredScale = FVector(1.35f);
		break;
	case ESeaCatchType::Snapper:
		DesiredMesh = Mesh_Snapper;
		DesiredScale = FVector(1.35f);
		break;
	case ESeaCatchType::YellowBoot:
		DesiredMesh = Mesh_YellowBoot;
		DesiredScale = FVector(1.25f);
		break;
	case ESeaCatchType::GoldNecklace:
		DesiredMesh = Mesh_GoldNecklace;
		DesiredScale = FVector(1.55f);
		break;
	}

	if (DesiredMesh && CatchMesh->GetStaticMesh() != DesiredMesh)
	{
		CatchMesh->SetStaticMesh(DesiredMesh);
	}

	if (CatchState == ECaughtSeaState::HeldInHand)
	{
		CatchMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		CatchMesh->SetCastShadow(false);
		SetActorScale3D(FVector(0.82f));
	}
	else if (CatchState == ECaughtSeaState::FlyingToShore)
	{
		CatchMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		CatchMesh->SetCastShadow(true);
		SetActorScale3D(DesiredScale);
	}
	else
	{
		CatchMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		CatchMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
		CatchMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		CatchMesh->SetCastShadow(true);
		SetActorScale3D(DesiredScale);
	}
}

void ACaughtSeaActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	FlopClock += DeltaTime;
	if (SlapRecoilTimer > 0.f)
	{
		SlapRecoilTimer = FMath::Max(0.f, SlapRecoilTimer - DeltaTime);
	}

	// Visual wriggling while held in first-person view
	if (CatchState == ECaughtSeaState::HeldInHand)
	{
		if (HoldingPrisoner)
		{
			const float WriggleYaw = FMath::Sin(FlopClock * 16.f) * 14.f;
			const float WriggleRoll = FMath::Cos(FlopClock * 21.f) * 18.f;
			const float SlapKick = (SlapRecoilTimer > 0.f) ? FMath::Sin((SlapRecoilTimer / 0.25f) * PI) * 48.f : 0.f;
			const FRotator Wriggle(SlapKick, -85.f + WriggleYaw, WriggleRoll);
			UCOMP_PrisonerCarry* Hands = HoldingPrisoner->GetCarryComponent();
			if (Hands->IsShownOnBody() && CatchMesh->GetStaticMesh() && CatchMesh->GetAttachParent() == HoldingPrisoner->GetMesh())
			{
				// G-61: everybody else sees it struggle between both hands, lying across
				const FBox Box = CatchMesh->GetStaticMesh()->GetBoundingBox();
				const FTransform Lies(FRotator(0.f, -90.f, 0.f).Quaternion(), FVector::ZeroVector, GetActorScale3D());
				const FTransform Middle = Hands->HoldInBodyHands(Box.TransformBy(Lies).GetExtent());
				const FQuat Turn = Middle.GetRotation() * Wriggle.Quaternion();
				SetActorLocationAndRotation(Middle.GetLocation() - Turn.RotateVector(Box.GetCenter() * GetActorScale3D()), Turn);
				return;
			}
			SetActorRelativeRotation(Wriggle);
		}
		return;
	}

	if (!HasAuthority())
	{
		return;
	}

	if (CatchState == ECaughtSeaState::FlyingToShore)
	{
		FlightAlpha = FMath::Min(1.f, FlightAlpha + DeltaTime / 0.52f);
		FVector Pos = FMath::Lerp(LaunchStartLoc, ShoreTargetLoc, FlightAlpha);
		Pos.Z += FMath::Sin(FlightAlpha * PI) * 115.f;
		SetActorLocation(Pos);
		SetActorRotation(FRotator(FlightAlpha * 180.f, FlopClock * 320.f, 0.f));

		if (FlightAlpha >= 1.f)
		{
			SetActorLocation(ShoreTargetLoc);
			if (IsLivingFish())
			{
				CatchState = ECaughtSeaState::FloppingOnGround;
				ACH_Prisoner* Caster = FishToTell > 0 ? OriginalCaster.Get() : nullptr;
				if (Caster)
				{
					if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Caster->GetController()))
					{
						PC->Client_ShowStatusMessage(FText::FromString(FishToTell > 1 ? FString::Printf(TEXT("%d balik yere dustu! [E] ile tek tek al, kacmadan yakala!"), FishToTell)
							: FString(TEXT("Balik yere dustu! [E] ile eline al, kacmadan yakala!"))));
					}
				}
			}
			else
			{
				CatchState = ECaughtSeaState::RestingOnGround;
				SetActorRotation(FRotator(0.f, FMath::FRandRange(0.f, 360.f), (CatchType == ESeaCatchType::YellowBoot) ? 0.f : 0.f));
			}
			RefreshMeshAndCollision();
		}
		return;
	}

	if (CatchState == ECaughtSeaState::FloppingOnGround)
	{
		FlopTotalTime += DeltaTime;

		FVector CurLoc = GetActorLocation();
		FVector ToSea = (SeaReturnLoc - CurLoc);
		ToSea.Z = 0.f;
		const float DistToSea2D = ToSea.Size();

		if (DistToSea2D <= 85.f || USeaWaterLibrary::IsPointInWater(this, CurLoc - FVector(0.f, 0.f, 8.f)) || FlopTotalTime >= StillFor + 16.f)
		{
			Multicast_PlayCatchSFX(1, CurLoc);
			if (ACH_Prisoner* Caster = OriginalCaster.Get())
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Caster->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("BALIK DENIZE KACTI! Yetisemedin!")), ENotifySeverity::Warning);
				}
			}
			Destroy();
			return;
		}

		const FVector MoveDir = ToSea / DistToSea2D;
		const float HopCycle = FMath::Abs(FMath::Sin(FlopClock * 9.5f));
		const float StepDist = FlopTotalTime < StillFor ? 0.f : (32.f + HopCycle * 46.f) * DeltaTime; // G-86
		FVector NextXY = CurLoc + MoveDir * StepDist;

		// Trace ground height so flopping fish hugs beach slopes & wooden piers cleanly
		float SurfaceZ = ShoreTargetLoc.Z;
		if (GetWorld())
		{
			FHitResult GroundHit;
			FCollisionQueryParams Params;
			Params.AddIgnoredActor(this);
			if (GetWorld()->LineTraceSingleByChannel(GroundHit, FVector(NextXY.X, NextXY.Y, CurLoc.Z + 90.f), FVector(NextXY.X, NextXY.Y, CurLoc.Z - 180.f), ECC_Visibility, Params))
			{
				SurfaceZ = GroundHit.ImpactPoint.Z;
			}
		}

		// If the slope dropped straight into the sea, the fish escaped!
		if (USeaWaterLibrary::IsPointInWater(this, FVector(NextXY.X, NextXY.Y, SurfaceZ - 4.f)))
		{
			Multicast_PlayCatchSFX(1, NextXY);
			if (ACH_Prisoner* Caster = OriginalCaster.Get())
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Caster->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("BALIK DENIZE KACTI! Yetisemedin!")), ENotifySeverity::Warning);
				}
			}
			Destroy();
			return;
		}

		NextXY.Z = SurfaceZ + 8.f + HopCycle * 22.f;
		SetActorLocation(NextXY);

		const float YawFacingSea = MoveDir.Rotation().Yaw;
		const float FlopRoll = FMath::Sin(FlopClock * 15.f) * 65.f;
		const float FlopPitch = FMath::Cos(FlopClock * 11.f) * 26.f;
		SetActorRotation(FRotator(FlopPitch, YawFacingSea, FlopRoll));
	}
}

void ACaughtSeaActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	if (!Prisoner)
	{
		return;
	}

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);

	// F4-06: for the first CatcherOnlySeconds only the one who caught it can take it
	if (ACH_Prisoner* Catcher = OriginalCaster.Get())
	{
		const float Age = GetGameTimeSinceCreation();
		const float CatcherOnly = CatcherOnlySeconds + StillFor; // G-86: he cannot take them all at once
		if (Catcher != Prisoner && Age < CatcherOnly && !bPutDown)
		{
			if (PC)
			{
				const FString Who = Catcher->GetPlayerState() ? Catcher->GetPlayerState()->GetPlayerName() : FString(TEXT("baskasinin"));
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Bu av %s'in! %d sn sonra alabilirsin."), *Who,
					FMath::CeilToInt(CatcherOnly - Age))), ENotifySeverity::Warning);
			}
			return;
		}
	}

	if (IsLivingFish())
	{
		if (CatchState == ECaughtSeaState::HeldInHand && HoldingPrisoner == Prisoner)
		{
			ApplySlapFromHolder(Prisoner);
			return;
		}
		if (CatchState == ECaughtSeaState::FloppingOnGround)
		{
			if (const ACaveOddity* Held = ACaveOddity::CarriedBy(Prisoner))
			{
				if (Held->TakesIn(FishItem(CatchType)) && Held->GetBasketRoom() > 0)
				{
					GiveFishTo(Prisoner); // G-118: straight into the basket in his hands, nobody has to slap it
				}
				return;
			}
			if (Prisoner->GetHeldFloppingFish() != nullptr)
			{
				if (PC)
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Elindeki baligi once iki kere tokatla!")), ENotifySeverity::Warning);
				}
				return;
			}
			CatchState = ECaughtSeaState::HeldInHand;
			HoldingPrisoner = Prisoner; // G-103: a slap it has had before it was let go still counts
			SetLifeSpan(0.f); // Never despawn while held in hand!
			RefreshMeshAndCollision();
			Prisoner->PickupFloppingFish(this);
			if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Baligi yakaladin! Cirpiniyor: [SOL TIK] veya [E] ile 2 kez tokatla!")));
			}
		}
		return;
	}

	// Non-living catch (YellowBoot or GoldNecklace): collect straight to inventory!
	if (CatchState == ECaughtSeaState::RestingOnGround)
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			if (CatchType == ESeaCatchType::YellowBoot)
			{
				FInventoryItemData Boot;
				Boot.ItemId = FName(TEXT("YellowBoot"));
				Boot.DisplayName = FText::FromString(TEXT("Sari Cizme"));
				Boot.Category = EItemCategory::LegalQuota;
				Boot.BaseValue = 15;
				Boot.Quantity = 1;
				Stash->AddLegalItem(Boot);
			}
			else
			{
				FInventoryItemData Necklace;
				Necklace.ItemId = FName(TEXT("GoldNecklace"));
				Necklace.DisplayName = FText::FromString(TEXT("Altin Kolye"));
				Necklace.Category = EItemCategory::Contraband;
				Necklace.BaseValue = 280;
				Necklace.QuotaValue = 1;
				Necklace.Quantity = 1;
				if (PC)
				{
					PC->OfferContrabandFind(Necklace, this);
				}
				else
				{
					Stash->AddContrabandItem(Necklace);
				}
			}
		}
		Multicast_PlayCatchSFX(0, GetActorLocation());
		Destroy();
	}
}

void ACaughtSeaActor::ApplySlapFromHolder(ACH_Prisoner* Holder)
{
	if (!HasAuthority() || !Holder || HoldingPrisoner != Holder || CatchState != ECaughtSeaState::HeldInHand)
	{
		return;
	}

	SlapsRemaining = FMath::Max(0, SlapsRemaining - 1);
	SlapRecoilTimer = 0.25f;
	Multicast_PlayCatchSFX(2, Holder->GetActorLocation());

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Holder->GetController());

	if (SlapsRemaining > 0)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("BALIGA TOKAT ATTIN! (1/2) Bir kez daha vur!")));
		}
		return;
	}

	GiveFishTo(Holder); // the second slap knocked it out
}

FInventoryItemData ACaughtSeaActor::FishItem(ESeaCatchType Type, int32 Quantity)
{
	const bool bSnapper = Type == ESeaCatchType::Snapper;
	FInventoryItemData Item;
	Item.ItemId = FName(TEXT("Fish"));
	Item.DisplayName = FText::FromString(bSnapper ? TEXT("Mercan Baligi") : TEXT("Uskumru Baligi"));
	Item.Category = EItemCategory::LegalQuota;
	Item.BaseValue = bSnapper ? 45 : 28;
	Item.QuotaValue = 1;
	Item.Quantity = Quantity;
	return Item;
}

void ACaughtSeaActor::GiveFishTo(ACH_Prisoner* To)
{
	if (UCOMP_PrisonerStash* Stash = To->GetStashComponent())
	{
		FInventoryItemData Fish = FishItem(CatchType);

		// F5-06 co-op (server): another prisoner fishing this shore with you -> one more fish, shown on screen
		AController* Partner = nullptr;
		const bool bCoop = URYWorkCoopSubsystem::NoteAndCheck(this, To->GetController(), EWorkJobType::Fishing, To->GetActorLocation(),
			URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Fishing), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Fishing), &Partner);
		if (bCoop)
		{
			Fish.Quantity += 1;
		}
		LastFishGiven = Fish.Quantity;
		To->ClearHeldFloppingFish(this); // G-89: the hands are free for the fish that lies still now
		Stash->AddLegalItem(Fish);
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(To->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d %s tuttun!"), Fish.Quantity, *Fish.DisplayName.ToString())
				+ (bCoop ? URYWorkCoopSubsystem::CoopSuffix(1, Partner) : FString())), ENotifySeverity::Success);
		}
	}

	Multicast_PlayCatchSFX(0, To->GetActorLocation());
	To->ClearHeldFloppingFish(this);
	Destroy();
}

bool ACaughtSeaActor::DropFromHolder(ACH_Prisoner* Holder, bool bOnPurpose)
{
	if (!HasAuthority() || !IsValid(Holder) || HoldingPrisoner != Holder || CatchState != ECaughtSeaState::HeldInHand)
	{
		return false;
	}
	FVector Drop;
	if (UCOMP_PrisonerCarry::FindGroundBefore(*Holder, 45.f, this, Drop))
	{
		Drop.Z += 8.0;
	}
	else if (bOnPurpose)
	{
		return false;
	}
	else
	{
		Drop = Holder->GetActorLocation() - FVector(0.0, 0.0, Holder->GetSimpleCollisionHalfHeight() - 8.0);
	}
	// G-102: alive it does not lie still on the load of a tuktuk, and would stay in the air when that drives off: it jumps off beside it
	FVector Beside;
	if (ATuktuk::FindGroundBeside(GetWorld(), Drop, this, Beside))
	{
		Drop = Beside + FVector(0.0, 0.0, 8.0);
	}
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	SetActorLocation(Drop);
	ShoreTargetLoc = Drop;
	CatchState = ECaughtSeaState::FloppingOnGround;
	HoldingPrisoner = nullptr;
	FlopTotalTime = 0.f;
	StillFor = bOnPurpose ? StillSecondsEach : 0.f;
	bPutDown = bPutDown || bOnPurpose;
	SetLifeSpan(60.f);
	RefreshMeshAndCollision();
	Holder->ClearHeldFloppingFish(this);
	ForceNetUpdate();
	return true;
}

FText ACaughtSeaActor::GetInteractPrompt_Implementation() const
{
	if (CatchState == ECaughtSeaState::HeldInHand)
	{
		return FText::FromString(FString::Printf(TEXT("[E] BALIGI TOKATLA (%d/2)"), 2 - SlapsRemaining));
	}
	if (IsLivingFish())
	{
		return FText::FromString(TEXT("[E] BALIGI YAKALA"));
	}
	if (CatchType == ESeaCatchType::YellowBoot)
	{
		return FText::FromString(TEXT("[E] SARI CIZME AL"));
	}
	return FText::FromString(TEXT("[E] ALTIN KOLYE AL"));
}

void ACaughtSeaActor::Multicast_PlayCatchSFX_Implementation(uint8 SfxMode, const FVector& Loc)
{
	if (!GetWorld())
	{
		return;
	}
	if (SfxMode == 2)
	{
		SlapRecoilTimer = 0.25f;
		if (SlapSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, SlapSound, Loc, 1.0f, FMath::FRandRange(1.15f, 1.35f));
		}
	}
	else if (SfxMode == 1 && SplashSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, SplashSound, Loc, 1.0f, 0.9f);
	}
	else if (SfxMode == 0 && CatchSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, CatchSound, Loc, 1.0f, 1.0f);
	}
}
