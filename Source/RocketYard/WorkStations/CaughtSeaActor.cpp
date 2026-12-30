#include "WorkStations/CaughtSeaActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYMatchStats.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FishSlap.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "WorkStations/Tuktuk.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/PlayerState.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

namespace
{
	constexpr float TailReach = 0.2f;   // G-235: how far the tip of the tail beats to each side, of its length
	constexpr float BodyRock = 0.045f;  // ... and how much the rest answers (radians)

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

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Bends(TEXT("/Game/Art/Fishing/Species/M_Shark.M_Shark"));
	if (Bends.Succeeded()) { BendingSkin = Bends.Object; }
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

// G-235: in the hands every machine hangs it up by itself (the camera for its holder, the body for the others). What the server sends about that is
// its own view of it: it pulled the fish to another place many times a second
void ACaughtSeaActor::OnRep_AttachmentReplication()
{
	if (CatchState != ECaughtSeaState::HeldInHand && !GetAttachmentReplication().AttachParent)
	{
		Super::OnRep_AttachmentReplication();
	}
}

void ACaughtSeaActor::OnRep_ReplicatedMovement()
{
	if (CatchState != ECaughtSeaState::HeldInHand)
	{
		Super::OnRep_ReplicatedMovement();
	}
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

	// G-235: in the hands it is part of him: nothing pushes it, and nobody is told where it is
	const bool bHeld = CatchState == ECaughtSeaState::HeldInHand;
	if (bHeld)
	{
		CatchMesh->SetSimulatePhysics(false);
		CatchMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	SetActorEnableCollision(!bHeld);
	if (HasAuthority() && IsReplicatingMovement() == bHeld)
	{
		SetReplicateMovement(!bHeld);
	}
	if (!bHeld)
	{
		ShownThrow = 0.0;
		ShownLife = 1.f;
	}
}

bool ACaughtSeaActor::GetModelBox(FBox& Out) const
{
	const UStaticMesh* Mesh = CatchMesh->GetStaticMesh();
	Out = Mesh ? Mesh->GetBoundingBox() : FBox(ForceInit);
	return Mesh != nullptr;
}

FString ACaughtSeaActor::GetGrabbedLine() const
{
	return TEXT("Balığı yakaladın, çırpınıyor! [SOL TIK] ile iki kez tokatla.");
}

void ACaughtSeaActor::BendTail(float Part)
{
	const UStaticMesh* Mesh = CatchMesh->GetStaticMesh();
	if (!Mesh || !BendingSkin || !IsLivingFish() || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const float Long = static_cast<float>(Mesh->GetBoundingBox().GetSize().X);
	if (!LivingSkin)
	{
		UMaterialInterface* Skin = CatchMesh->GetMaterial(0);
		LivingSkin = UMaterialInstanceDynamic::Create(BendingSkin, this);
		for (const FName Name : { FName(TEXT("BC")), FName(TEXT("N")), FName(TEXT("ORM")) })
		{
			UTexture* Texture = nullptr;
			if (!Skin || !Skin->GetTextureParameterValue(Name, Texture) || !Texture)
			{
				BendingSkin = nullptr; // another kind of skin: it stays as it is
				LivingSkin = nullptr;
				return;
			}
			LivingSkin->SetTextureParameterValue(Name, Texture);
		}
		FLinearColor Rim;
		float Lift = 0.f;
		if (Skin->GetVectorParameterValue(FName(TEXT("Rim")), Rim))
		{
			LivingSkin->SetVectorParameterValue(TEXT("Rim"), Rim);
		}
		if (Skin->GetScalarParameterValue(FName(TEXT("Lift")), Lift))
		{
			LivingSkin->SetScalarParameterValue(TEXT("Lift"), Lift);
		}
		LivingSkin->SetScalarParameterValue(TEXT("BodyLength"), Long);
		CatchMesh->SetMaterial(0, LivingSkin);
	}
	LivingSkin->SetScalarParameterValue(TEXT("Swing"), Part * TailReach * Long);
}

void ACaughtSeaActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	FlopClock += DeltaTime;
	UpdateSlap(DeltaTime);
	{
		// G-235: the hands that hold it are posed after it, in the same frame
		const bool bOwnView = CatchState == ECaughtSeaState::HeldInHand && IsValid(HoldingPrisoner) && !HoldingPrisoner->GetCarryComponent()->IsShownOnBody();
		URYFirstPersonHands::TickBeforeHandsOf(*this, BeforeHandsOf, bOwnView ? HoldingPrisoner.Get() : nullptr);
	}
	if (CatchState == ECaughtSeaState::FloppingOnGround)
	{
		BendTail(0.8f * FMath::Sin(FlopClock * 15.f));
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
			CatchMesh->SetVisibility(bSeen, true);
		}
		if (HoldingPrisoner && CatchMesh->IsVisible())
		{
			ShowInHands(DeltaTime);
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

// ---------------------------------------------------------------------------------------------------------------------
// G-181: slapped from the right and from the left

bool ACaughtSeaActor::WantSlap()
{
	if (CatchState != ECaughtSeaState::HeldInHand)
	{
		return false;
	}
	if (SlapTime < FRYFishSlap::Length)
	{
		bSlapWanted = SlapIndex == 0;
		return false;
	}
	// The count of the server may still be on its way: what was shown just now has happened. When it did not count there, the next click repeats it
	const int32 Index = FMath::Max(2 - SlapsRemaining, SlapTime < 1.2f ? SlapIndex + 1 : 0);
	bSlapWanted = false;
	if (Index > 1)
	{
		return false; // it is out already
	}
	StartSlap(Index);
	return true;
}

void ACaughtSeaActor::StartSlap(int32 Index)
{
	SlapIndex = Index;
	SlapTime = 0.f;
}

void ACaughtSeaActor::UpdateSlap(float DeltaTime)
{
	const float Before = SlapTime;
	SlapTime = FMath::Min(100.f, SlapTime + DeltaTime);
	if (CatchState != ECaughtSeaState::HeldInHand || !IsValid(HoldingPrisoner))
	{
		bSlapWanted = false;
		return;
	}
	if (Before < FRYFishSlap::Contact && SlapTime >= FRYFishSlap::Contact && URYTactileFX::ShowsCosmetics(this))
	{
		const float Side = static_cast<float>(FRYFishSlap::Sign(FRYFishSlap::SideOf(SlapIndex)));
		const FVector Right = HoldingPrisoner->GetActorRightVector();
		FBox Box(ForceInit);
		const FVector Head = GetActorTransform().TransformPosition(GetModelBox(Box) ? FVector(Box.Max.X * 0.6, 0.0, 0.0) : FVector::ZeroVector);
		if (SlapSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, SlapSound, Head, 1.0f, SlapIndex == 0 ? FMath::FRandRange(1.2f, 1.35f) : FMath::FRandRange(1.05f, 1.15f));
		}
		FRYBurstParams Drops = IsMole() ? FRYBurstParams::Chips(FLinearColor(0.30f, 0.21f, 0.13f), 7) : FRYBurstParams::Splash(9); // G-341: the soil out of its fur
		Drops.SizeCm = 0.8f; // right before the eyes
		Drops.Speed = 170.f;
		URYTactileFX::Burst(this, Head, -Right * Side + FVector(0.0, 0.0, 0.5), Drops);
		if (HoldingPrisoner->IsLocallyControlled())
		{
			URYTactileFX::CameraKick(HoldingPrisoner, FVector(0.0, -0.7 * Side, 0.0), FRotator(0.f, -0.8f * Side, -1.1f * Side));
			URYTactileFX::FovPunch(HoldingPrisoner, SlapIndex == 0 ? -1.2f : -2.f);
		}
	}
	if (bSlapWanted && SlapTime >= FRYFishSlap::Length && HoldingPrisoner->IsLocallyControlled())
	{
		HoldingPrisoner->GetToolsComponent()->SlapHeldFish();
	}
}

void ACaughtSeaActor::ShowInHands(float DeltaTime)
{
	if (!IsValid(HoldingPrisoner))
	{
		return; // on a guest's machine his hands can know of it first
	}
	FBox Box(ForceInit);
	UCOMP_PrisonerCarry* Carry = HoldingPrisoner->GetCarryComponent();
	const bool bOnBody = Carry->IsShownOnBody();
	if (!GetModelBox(Box) || CatchMesh->GetAttachParent() != HoldingPrisoner->GetToolsComponent()->GetCatchParent())
	{
		return; // UCOMP_PrisonerTools hangs it there in a moment
	}
	const FVector Scale = GetActorScale3D(), Middle = Box.GetCenter() * Scale, Half = Box.GetExtent() * Scale;
	// Everything here in the holder's directions: x ahead, y to the right, z up. The model: head +X, back +Z.
	// The hands hold it at its lower third, and it turns about that place
	constexpr double Low = 0.39, Cheek = 0.5; // parts of half its length, as in UCOMP_PrisonerCarry::HoldInBodyHands
	const FVector Pivot(Middle.X - Low * Half.X, Middle.Y, Middle.Z);

	const bool bSlapped = SlapIndex != INDEX_NONE && (SlapTime < 1.5f || (SlapIndex == 1 && SlapsRemaining <= 0)); // still here after that: awake again
	const bool bOut = bSlapped && SlapIndex == 1 && SlapTime >= FRYFishSlap::Contact;
	const int32 Side = FRYFishSlap::SideOf(FMath::Max(0, SlapIndex));
	const double S = FRYFishSlap::Sign(Side);
	ShownThrow = bSlapped ? FMath::DegreesToRadians(FRYFishSlap::Thrown(SlapTime, SlapIndex == 1)) : FMath::FInterpTo(ShownThrow, 0.0, static_cast<double>(DeltaTime), 8.0);
	ShownLife = FMath::FInterpTo(ShownLife, bOut ? 0.f : 1.f, DeltaTime, bOut ? 9.f : 3.f);
	const double Thrown = ShownThrow;

	// Its belly to him and its face a little towards him, so that the slaps meet its cheeks
	const FQuat Upright = FRotationMatrix::MakeFromXZ(FVector(-0.22, 0.0, 0.97), FVector(0.97, 0.0, 0.22)).ToQuat();
	const FVector Along = Upright.GetAxisX();
	// G-235: it stays in the palm and beats its tail; the rest of it only answers a little. A slap has it for itself, and knocked out it hangs still
	const float Flap = FRYFishSlap::Flap(FlopClock) * ShownLife * (bSlapped ? FRYFishSlap::Free(SlapTime) : 1.f);
	BendTail(Flap);
	const FQuat Wriggle(FVector::ForwardVector, BodyRock * Flap);
	const FQuat Turn = FQuat(FVector::ForwardVector, S * Thrown) * Wriggle * Upright;

	const FRYSlapHand Slap = bSlapped ? FRYFishSlap::Hand(Side, SlapTime) : FRYSlapHand();
	const FVector FromGrip = Along * ((Low + Cheek) * Half.X) + FVector(0.0, S * 0.8 * Half.Y, 0.0) + Slap.Offset; // the palm, from the pivot
	if (bOnBody)
	{
		// G-61: everybody else sees it in the hands of the body
		const FTransform At = Carry->HoldInBodyHands(FVector(Half.Z, Half.Y, Half.X));
		const FQuat World = At.GetRotation() * Turn;
		const FVector Grip(0.0, 0.0, -Low * Half.X);
		SetActorLocationAndRotation(At.TransformPosition(Grip) - World.RotateVector(Pivot), World);
		if (Slap.Weight > 0.f)
		{
			Carry->SwingHoldingHand(Side, Grip + FromGrip, Slap.Palm, Slap.Fingers, Slap.Weight);
		}
		return;
	}
	const FVector Grip(45.0, 3.0, -20.0);
	SetActorRelativeLocation(Grip - Turn.RotateVector(Pivot));
	SetActorRelativeRotation(Turn);
	if (URYFirstPersonHands* Hands = HoldingPrisoner->GetFirstPersonHands())
	{
		FRYFishGrip Holds;
		Holds.Grip = Grip;
		Holds.Along = (FQuat(FVector::ForwardVector, S * Thrown) * Wriggle).RotateVector(Along); // the hand that holds it goes along: the fish never slips in it
		Holds.Radius = FMath::Clamp(0.4 * (Half.Y + Half.Z), 2.0, 7.5);
		Holds.Apart = FMath::Max(0.0, 0.8 * Half.Y - Holds.Radius);
		Holds.SlapSide = Slap.Weight > 0.f ? Side : INDEX_NONE;
		Holds.SlapAt = Grip + FromGrip;
		Holds.SlapPalm = Slap.Palm;
		Holds.SlapFingers = Slap.Fingers;
		Holds.SlapWeight = Slap.Weight;
		Hands->HoldFish(Holds);
	}
}

void ACaughtSeaActor::GiveKnockedOut()
{
	if (CatchState == ECaughtSeaState::HeldInHand && IsValid(HoldingPrisoner) && HoldingPrisoner->GetController() && HoldingPrisoner->GetHeldFloppingFish() == this)
	{
		GiveFishTo(HoldingPrisoner);
	}
}

void ACaughtSeaActor::WakeUp()
{
	GetWorldTimerManager().ClearTimer(KnockedOutTimer);
	SlapsRemaining = FMath::Max(1, SlapsRemaining);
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
		PC->Client_ShowStatusMessage(FText::FromString(GetGrabbedLine()));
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
	WakeUp();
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
	if (!HasAuthority() || bGiven || IsActorBeingDestroyed() || !Holder || HoldingPrisoner != Holder || CatchState != ECaughtSeaState::HeldInHand || SlapsRemaining <= 0)
	{
		return;
	}

	--SlapsRemaining;
	Multicast_PlayCatchSFX(SlapsRemaining > 0 ? 2 : 3, Holder->GetActorLocation());

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Holder->GetController());

	if (SlapsRemaining > 0)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(IsMole() ? TEXT("Köstebeğe tokat attın! Bir kez daha vur.") : TEXT("Balığa tokat attın! Bir kez daha vur.")));
		}
		return;
	}

	// The second slap knocks it out. G-181: it is his as soon as everybody has seen that
	GetWorldTimerManager().SetTimer(KnockedOutTimer, this, &ACaughtSeaActor::GiveKnockedOut, FRYFishSlap::KnockedOut, false);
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

	if (To->GetStashComponent())
	{
		const FInventoryItemData Fish = FishItem(CatchType, WeightKg);

		RYStats::Add(To, ERYStat::Fish, 1); // G-173; G-195: one fish caught is one fish, also beside a partner
		To->ClearHeldFloppingFish(this); // G-89: the hands are free for the fish that lies still now
		if (!ACaveOddity::GiveOnBack(To, Fish)) // G-198: the big one hangs on his back
		{
			ACaveOddity::GiveGoods(To, Fish, true); // G-166: it stays in the hands it was slapped in, whatever tool he carries
		}
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(To->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+1 %s tuttun!"), *Fish.DisplayName.ToString())), ENotifySeverity::Success);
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
	if (SlapsRemaining <= 0 && bOnPurpose)
	{
		GiveFishTo(Holder); // G-181: knocked out already, it is his; the next press puts it down as goods
		return true;
	}
	WakeUp();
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
		return FText::FromString(FString::Printf(TEXT("[SOL TIK] Balığı tokatla (%d/2)"), 2 - SlapsRemaining));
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
	if (SfxMode >= 2)
	{
		// G-181: who slaps has seen it start with his click
		if (const int32 Index = SfxMode - 2; SlapIndex != Index || SlapTime > 1.2f)
		{
			StartSlap(Index);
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
