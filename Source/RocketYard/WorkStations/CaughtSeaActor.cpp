#include "WorkStations/CaughtSeaActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYMatchStats.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "WorkStations/Tuktuk.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/PlayerState.h"

namespace
{
	/** The fish are no ground: two that hop for the same water would climb on each other */
	void IgnoreFish(const UWorld* World, FCollisionQueryParams& Params)
	{
		for (TActorIterator<ACaughtSeaActor> It(World); It; ++It)
		{
			Params.AddIgnoredActor(*It);
		}
	}
}

ACaughtSeaActor::ACaughtSeaActor()
{
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(30.f);
	PrimaryActorTick.bCanEverTick = true;

	CatchMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CatchMesh"));
	SetRootComponent(CatchMesh);
	CatchMesh->SetMobility(EComponentMobility::Movable);
	CatchMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	GrabShape = CreateDefaultSubobject<USphereComponent>(TEXT("GrabShape"));
	GrabShape->SetupAttachment(CatchMesh);
	GrabShape->SetUsingAbsoluteScale(true);
	GrabShape->InitSphereRadius(28.f);
	GrabShape->SetCollisionResponseToAllChannels(ECR_Ignore);
	GrabShape->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GrabShape->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GrabShape->SetGenerateOverlapEvents(false);
	GrabShape->SetCanEverAffectNavigation(false);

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
	DOREPLIFETIME(ACaughtSeaActor, WeightKg);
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

void ACaughtSeaActor::InitCatch(ESeaCatchType InType, const FVector& InLaunchStart, const FVector& InShoreTarget, const FVector& InSeaReturnLoc, float InWaterZ, ACH_Prisoner* InOriginalCaster, float InKg)
{
	CatchType = InType;
	WeightKg = InKg > 0.f ? InKg : FRYSeaCatch::RollKg(InType);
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
	IgnoreFish(World, Params);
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

	// G-163: as big as it is heavy
	const FVector DesiredScale(FRYSeaCatch::SizeOf(CatchType, WeightKg));
	UStaticMesh* DesiredMesh = FRYSeaCatch::Get(CatchType).Mesh;
	if (DesiredMesh && CatchMesh->GetStaticMesh() != DesiredMesh)
	{
		CatchMesh->SetStaticMesh(DesiredMesh);
	}

	if (CatchState == ECaughtSeaState::HeldInHand)
	{
		CatchMesh->SetCastShadow(false);
		// In the hand no fish is longer than two hands can hold before the eyes
		const float Long = DesiredMesh ? DesiredMesh->GetBoundingBox().GetSize().X * DesiredScale.X : 50.f;
		SetActorScale3D(DesiredScale * FMath::Min(1.f, 52.f / FMath::Max(1.f, Long)));
	}
	else
	{
		CatchMesh->SetCastShadow(true);
		SetActorScale3D(DesiredScale);
	}

	if (CatchState != ECaughtSeaState::HeldInHand && !CatchMesh->IsVisible())
	{
		CatchMesh->SetVisibility(true); // G-177: see Tick
	}

	const bool bCanBeGrabbed = CatchState == ECaughtSeaState::FloppingOnGround || CatchState == ECaughtSeaState::RestingOnGround;
	if (bCanBeGrabbed && DesiredMesh)
	{
		const FBox Box = DesiredMesh->GetBoundingBox();
		GrabShape->SetRelativeLocation(Box.GetCenter());
		GrabShape->SetSphereRadius(static_cast<float>(FMath::Clamp(Box.GetExtent().X * DesiredScale.X * 0.8, 32.0, 45.0)));
	}
	GrabShape->SetCollisionEnabled(bCanBeGrabbed ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

void ACaughtSeaActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	FlopClock += DeltaTime;
	if (SlapRecoilTimer > 0.f)
	{
		SlapRecoilTimer = FMath::Max(0.f, SlapRecoilTimer - DeltaTime);
	}

	// G-158: it does not stay in the air for ever when its holder leaves the game
	if (HasAuthority() && CatchState == ECaughtSeaState::HeldInHand)
	{
		const bool bHeld = IsValid(HoldingPrisoner) && HoldingPrisoner->GetController() && HoldingPrisoner->GetHeldFloppingFish() == this;
		HeldByNobody = bHeld ? 0.f : HeldByNobody + DeltaTime;
		if (HeldByNobody > 1.f)
		{
			DropByItself();
			return;
		}
	}

	// Visual wriggling while held in first-person view
	if (CatchState == ECaughtSeaState::HeldInHand)
	{
		// G-177: the fish it turned into can reach a guest's machine before the end of this one does: only one of the two is ever seen in the hands
		if (const bool bSeen = !ACaveOddity::CarriedBy(HoldingPrisoner); bSeen != CatchMesh->IsVisible())
		{
			CatchMesh->SetVisibility(bSeen);
		}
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
		Pos.Z = FMath::Max(Pos.Z, AFishingBobber::GroundAt(GetWorld(), Pos, FMath::Max(LaunchStartLoc.Z, ShoreTargetLoc.Z) + 130.0) + 10.0); // G-166: over the beach, not through it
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
						PC->Client_ShowStatusMessage(FText::FromString(FishToTell > 1 ? FString::Printf(TEXT("%d balık yere düştü! [E] ile tek tek al, kaçmadan yakala!"), FishToTell)
							: FString(TEXT("Balık yere düştü! [E] ile eline al, kaçmadan yakala!"))));
					}
				}
			}
			else
			{
				CatchState = ECaughtSeaState::RestingOnGround;
				SetActorRotation(FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f));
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
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balık denize kaçtı! Yetişemedin.")), ENotifySeverity::Warning);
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
			IgnoreFish(GetWorld(), Params);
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
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balık denize kaçtı! Yetişemedin.")), ENotifySeverity::Warning);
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
				const FString Who = Catcher->GetPlayerState() ? Catcher->GetPlayerState()->GetPlayerName() : FString(TEXT("Başkası"));
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Bunu %s tuttu, %d sn sonra alabilirsin."), *Who,
					FMath::CeilToInt(CatcherOnly - Age))), ENotifySeverity::Warning);
			}
			return;
		}
	}

	if (IsLivingFish()) // (G-177: in the hands it is slapped with the left button only: UCOMP_PrisonerTools::HandlePrimaryUse)
	{
		if (CatchState == ECaughtSeaState::FloppingOnGround)
		{
			if (const ACaveOddity* Held = ACaveOddity::CarriedBy(Prisoner))
			{
				if (Held->TakesIn(FishItem(CatchType)) && Held->GetBasketRoom() > 0)
				{
					GiveFishTo(Prisoner); // G-118: straight into the basket in his hands, nobody has to slap it
				}
				else if (PC && ACaveOddity::IsTooBig(FishItem(CatchType)))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bu balık sepete sığmaz! Sepeti bırak, iki elinle tut.")), ENotifySeverity::Warning);
				}
				return;
			}
			if (Prisoner->GetHeldFloppingFish() != nullptr)
			{
				if (PC)
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Önce elindeki balığı iki kez tokatla!")), ENotifySeverity::Warning);
				}
				return;
			}
			PutInHandOf(*Prisoner);
		}
		return;
	}

}

void ACaughtSeaActor::PutInHandOf(ACH_Prisoner& Who)
{
	CatchState = ECaughtSeaState::HeldInHand;
	HoldingPrisoner = &Who; // G-103: a slap it has had before it was let go still counts
	HeldByNobody = 0.f;
	SetLifeSpan(0.f); // Never despawn while held in hand!
	RefreshMeshAndCollision();
	Who.PickupFloppingFish(this);
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Who.GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balığı yakaladın, çırpınıyor! [Sol Tık] ile iki kez tokatla.")));
	}
}

bool ACaughtSeaActor::CanGrabFromLine(const ACH_Prisoner& Friend, ESeaCatchType Type, FString& OutWhyNot)
{
	if (Friend.GetHeldFloppingFish())
	{
		OutWhyNot = TEXT("Önce elindeki balığı iki kez tokatla!");
		return false;
	}
	if (const ACaveOddity* Held = ACaveOddity::CarriedBy(&Friend); Held && Held->TakesIn(FishItem(Type)))
	{
		OutWhyNot = TEXT("Sepetinde yer yok!");
		return Held->GetBasketRoom() > 0;
	}
	OutWhyNot = TEXT("Ellerin dolu!");
	return !Friend.GetCarriedActor() && !Friend.IsSeated();
}

void ACaughtSeaActor::GrabFromLine(ACH_Prisoner& Friend)
{
	if (!HasAuthority())
	{
		return;
	}
	OriginalCaster = &Friend;
	if (ACaveOddity::CarriedBy(&Friend))
	{
		GiveFishTo(&Friend); // G-118: into the basket in his hands
		return;
	}
	PutInHandOf(Friend);
}

void ACaughtSeaActor::DropByItself()
{
	FVector At = GetActorLocation();
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FishFalls), false, this);
	IgnoreFish(GetWorld(), Params);
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	if (IsValid(HoldingPrisoner))
	{
		HoldingPrisoner->ClearHeldFloppingFish(this);
		Params.AddIgnoredActor(HoldingPrisoner);
	}
	if (!GetWorld()->LineTraceSingleByChannel(Hit, At, At - FVector(0.0, 0.0, 600.0), ECC_Visibility, Params)
		|| USeaWaterLibrary::IsPointInWater(this, Hit.ImpactPoint))
	{
		Multicast_PlayCatchSFX(1, At); // into the sea
		Destroy();
		return;
	}
	At.Z = Hit.ImpactPoint.Z + 8.0;
	SetActorLocation(At);
	ShoreTargetLoc = At;
	CatchState = ECaughtSeaState::FloppingOnGround;
	HoldingPrisoner = nullptr;
	HeldByNobody = FlopTotalTime = 0.f;
	StillFor = StillSecondsEach;
	bPutDown = true;
	SetLifeSpan(60.f);
	RefreshMeshAndCollision();
	ForceNetUpdate();
}

void ACaughtSeaActor::ApplySlapFromHolder(ACH_Prisoner* Holder)
{
	if (!HasAuthority() || bGiven || IsActorBeingDestroyed() || !Holder || HoldingPrisoner != Holder || CatchState != ECaughtSeaState::HeldInHand)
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
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balığa tokat attın! Bir kez daha vur.")));
		}
		return;
	}

	GiveFishTo(Holder); // the second slap knocked it out
}

void ACaughtSeaActor::GiveFishTo(ACH_Prisoner* To)
{
	if (bGiven || IsActorBeingDestroyed() || !To)
	{
		return; // G-177: one fish is one fish
	}
	bGiven = true;
	// Out of sight and out of the hands before the goods come into them: nobody sees two
	SetActorHiddenInGame(true);
	SetActorEnableCollision(false);
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);

	if (UCOMP_PrisonerStash* Stash = To->GetStashComponent())
	{
		const FInventoryItemData Fish = FishItem(CatchType, WeightKg);

		// F5-06 co-op (server): another prisoner fishing this shore with you -> one more fish, shown on screen
		AController* Partner = nullptr;
		const bool bCoop = URYWorkCoopSubsystem::NoteAndCheck(this, To->GetController(), EWorkJobType::Fishing, To->GetActorLocation(),
			URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Fishing), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Fishing), &Partner);
		LastFishGiven = bCoop ? 2 : 1;
		RYStats::Add(To, ERYStat::Fish, LastFishGiven); // G-173
		To->ClearHeldFloppingFish(this); // G-89: the hands are free for the fish that lies still now
		ACaveOddity::GiveGoods(To, Fish, true); // G-166: it stays in the hands it was slapped in, whatever tool he carries
		if (bCoop)
		{
			const ESeaCatchType More = CatchType == ESeaCatchType::Tuna ? ESeaCatchType::Mullet : CatchType; // a second tuna would be a gift
			Stash->AddLegalItem(FishItem(More, FRYSeaCatch::RollKg(More))); // G-163: a fish of its own, with its own weight
		}
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(To->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d %s tuttun!"), LastFishGiven, *Fish.DisplayName.ToString())
				+ (bCoop ? URYWorkCoopSubsystem::CoopSuffix(1, Partner) : FString())), ENotifySeverity::Success);
		}
	}

	Multicast_PlayCatchSFX(0, To->GetActorLocation());
	To->ClearHeldFloppingFish(this);
	Destroy();
}

bool ACaughtSeaActor::DropFromHolder(ACH_Prisoner* Holder, bool bOnPurpose)
{
	if (!HasAuthority() || bGiven || !IsValid(Holder) || HoldingPrisoner != Holder || CatchState != ECaughtSeaState::HeldInHand)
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
		return FText::FromString(FString::Printf(TEXT("[Sol Tık] Balığı tokatla (%d/2)"), 2 - SlapsRemaining));
	}
	if (IsLivingFish())
	{
		return FText::FromString(TEXT("[E] Balığı yakala"));
	}
	return FText::GetEmpty();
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
