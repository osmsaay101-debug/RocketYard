#include "WorkStations/MineElevator.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Components/StaticMeshComponent.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/ConstructorHelpers.h"
#include "Net/UnrealNetwork.h"

// ============================================================================
// AMineShaftFloorModule (1-Floor 12-Piece Modular Wooden Shaft Skeleton)
// ============================================================================

AMineShaftFloorModule::AMineShaftFloorModule()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	InteractBox->SetupAttachment(RootScene);
	InteractBox->SetBoxExtent(FVector(210.f, 210.f, 250.f));
	InteractBox->SetRelativeLocation(FVector(0.f, 0.f, 250.f));
	InteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> PostMesh(TEXT("/Game/Art/MineElevator/SM_ShaftTimber_Post.SM_ShaftTimber_Post"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeamMesh(TEXT("/Game/Art/MineElevator/SM_ShaftTimber_Beam.SM_ShaftTimber_Beam"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BraceMesh(TEXT("/Game/Art/MineElevator/SM_ShaftTimber_XBrace.SM_ShaftTimber_XBrace"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> LadderMesh(TEXT("/Game/Art/MineElevator/SM_ShaftTimber_Ladder.SM_ShaftTimber_Ladder"));

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> GhostMat(TEXT("/Game/Art/MineElevator/M_Shaft_GhostPreview.M_Shaft_GhostPreview"));
	if (GhostMat.Succeeded()) { GhostPreviewMaterial = GhostMat.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> HammerSfx(TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
	if (HammerSfx.Succeeded()) { TimberHammerSound = HammerSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> BellSfx(TEXT("/Game/Audio/Environment/SFX_Mine_ElevatorBell.SFX_Mine_ElevatorBell"));
	if (BellSfx.Succeeded()) { FloorCompleteBellSound = BellSfx.Object; }

	auto AddPiece = [this](const TCHAR* Name, UStaticMesh* Mesh, const FVector& Loc, const FRotator& Rot)
	{
		UStaticMeshComponent* Comp = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Comp->SetupAttachment(RootScene);
		Comp->SetRelativeLocation(Loc);
		Comp->SetRelativeRotation(Rot);
		if (Mesh)
		{
			Comp->SetStaticMesh(Mesh);
		}
		TimberPieces.Add(Comp);
	};

	const float HalfSpan = 165.f; // 3.30m clear shaft around 2.59m elevator cage!

	// 0..3: 4 Vertical Corner Posts (5.0m tall)
	AddPiece(TEXT("Post_FL"), PostMesh.Object, FVector( HalfSpan, -HalfSpan, 0.f), FRotator::ZeroRotator);
	AddPiece(TEXT("Post_FR"), PostMesh.Object, FVector( HalfSpan,  HalfSpan, 0.f), FRotator::ZeroRotator);
	AddPiece(TEXT("Post_BL"), PostMesh.Object, FVector(-HalfSpan, -HalfSpan, 0.f), FRotator::ZeroRotator);
	AddPiece(TEXT("Post_BR"), PostMesh.Object, FVector(-HalfSpan,  HalfSpan, 0.f), FRotator::ZeroRotator);

	// 4..7: 4 Horizontal Top-Rim Crossbeams (keeps bottom +X open for cage exit!)
	AddPiece(TEXT("Beam_FrontTop"), BeamMesh.Object, FVector( HalfSpan, 0.f, 488.f), FRotator::ZeroRotator);
	AddPiece(TEXT("Beam_BackTop"),  BeamMesh.Object, FVector(-HalfSpan, 0.f, 488.f), FRotator::ZeroRotator);
	AddPiece(TEXT("Beam_LeftTop"),  BeamMesh.Object, FVector(0.f, -HalfSpan, 488.f), FRotator(0.f, 90.f, 0.f));
	AddPiece(TEXT("Beam_RightTop"), BeamMesh.Object, FVector(0.f,  HalfSpan, 488.f), FRotator(0.f, 90.f, 0.f));

	// 8..10: 3 Diagonal X-Braces (Back, Left, Right — Front +X stays open for entry/exit!)
	AddPiece(TEXT("XBrace_Back"),  BraceMesh.Object, FVector(-HalfSpan, 0.f, 250.f), FRotator::ZeroRotator);
	AddPiece(TEXT("XBrace_Left"),  BraceMesh.Object, FVector(0.f, -HalfSpan, 250.f), FRotator(0.f, 90.f, 0.f));
	AddPiece(TEXT("XBrace_Right"), BraceMesh.Object, FVector(0.f,  HalfSpan, 250.f), FRotator(0.f, 90.f, 0.f));

	// 11: 1 Side Safety Ladder
	AddPiece(TEXT("SafetyLadder"), LadderMesh.Object, FVector(-HalfSpan + 18.f, -95.f, 0.f), FRotator::ZeroRotator);
}

void AMineShaftFloorModule::BeginPlay()
{
	Super::BeginPlay();

	// Cache each piece's original Hurda-Pop wood/iron materials before applying ghost preview
	CachedSolidMaterials.SetNum(TimberPieces.Num());
	for (int32 i = 0; i < TimberPieces.Num(); ++i)
	{
		if (UStaticMeshComponent* Comp = TimberPieces[i])
		{
			const int32 NumMats = Comp->GetNumMaterials();
			CachedSolidMaterials[i].SetNum(NumMats);
			for (int32 m = 0; m < NumMats; ++m)
			{
				CachedSolidMaterials[i][m] = Comp->GetMaterial(m);
			}
		}
	}

	RefreshPieceVisuals();
}

void AMineShaftFloorModule::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineShaftFloorModule, BuiltPieceCount);
}

void AMineShaftFloorModule::OnRep_BuiltPieceCount()
{
	RefreshPieceVisuals();
}

void AMineShaftFloorModule::RefreshPieceVisuals()
{
	for (int32 i = 0; i < TimberPieces.Num(); ++i)
	{
		UStaticMeshComponent* Comp = TimberPieces[i];
		if (!Comp)
		{
			continue;
		}

		const bool bBuilt = (i < BuiltPieceCount);
		if (bBuilt)
		{
			Comp->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			Comp->SetCollisionProfileName(TEXT("BlockAll"));
			if (CachedSolidMaterials.IsValidIndex(i))
			{
				for (int32 m = 0; m < CachedSolidMaterials[i].Num(); ++m)
				{
					if (CachedSolidMaterials[i][m])
					{
						Comp->SetMaterial(m, CachedSolidMaterials[i][m]);
					}
				}
			}
		}
		else
		{
			Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			if (GhostPreviewMaterial)
			{
				const int32 NumMats = FMath::Max(1, Comp->GetNumMaterials());
				for (int32 m = 0; m < NumMats; ++m)
				{
					Comp->SetMaterial(m, GhostPreviewMaterial);
				}
			}
		}
	}
}

void AMineShaftFloorModule::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());

	if (IsCompleted())
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Kat %d ahsap saft iskeleti zaten tamam!"), FloorIndex)));
		}
		return;
	}

	if (bRequireWoodFromBasket && Prisoner)
	{
		UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		bool bConsumedWood = false;
		if (Stash)
		{
			for (int32 idx = 0; idx < Stash->LegalBasket.Num(); ++idx)
			{
				if (Stash->LegalBasket[idx].ItemId == FName(TEXT("Wood")) && Stash->LegalBasket[idx].Quantity > 0)
				{
					Stash->LegalBasket[idx].Quantity -= 1;
					if (Stash->LegalBasket[idx].Quantity <= 0)
					{
						Stash->LegalBasket.RemoveAt(idx);
					}
					bConsumedWood = true;
					break;
				}
			}
		}
		if (!bConsumedWood)
		{
			if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ahsap parca takmak icin sepetinde 1 ODUN olmali! (Ormandan kes)")));
			}
			return;
		}
	}

	BuiltPieceCount = FMath::Clamp(BuiltPieceCount + 1, 0, TimberPieces.Num());
	RefreshPieceVisuals();

	const bool bJustFinished = IsCompleted();
	Multicast_PlayTimberInstallFX(bJustFinished);

	if (bJustFinished)
	{
		if (LinkedElevator)
		{
			LinkedElevator->UnlockFloor(FloorIndex);
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Kat %d Ahsap Iskeleti TAMAMLANDI! Asansor artik bu kata inebilir!"), FloorIndex)));
		}
	}
	else if (PC)
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Kat %d Saft Iskeleti: %d / %d ahsap parca takildi"), FloorIndex, BuiltPieceCount, TimberPieces.Num())));
	}
}

FText AMineShaftFloorModule::GetInteractPrompt_Implementation() const
{
	if (IsCompleted())
	{
		return FText::FromString(FString::Printf(TEXT("Kat %d Saft Iskeleti Tamam (%d/%d)"), FloorIndex, BuiltPieceCount, TimberPieces.Num()));
	}
	return FText::FromString(FString::Printf(TEXT("[E] Ahsap Saft Parcasi Tak (%d/%d) [1 Odun]"), BuiltPieceCount, TimberPieces.Num()));
}

void AMineShaftFloorModule::Multicast_PlayTimberInstallFX_Implementation(bool bFloorCompleted)
{
	if (TimberHammerSound && GetWorld())
	{
		UGameplayStatics::PlaySoundAtLocation(this, TimberHammerSound, GetActorLocation() + FVector(0.f, 0.f, 200.f), 1.0f, FMath::FRandRange(0.92f, 1.08f));
	}
	if (bFloorCompleted && FloorCompleteBellSound && GetWorld())
	{
		UGameplayStatics::PlaySoundAtLocation(this, FloorCompleteBellSound, GetActorLocation() + FVector(0.f, 0.f, 300.f), 1.0f, 1.0f);
	}
}

// ============================================================================
// AMineElevator (Concept A Suspended Cage + Spinning Pulley + Stretching Cable)
// ============================================================================

AMineElevator::AMineElevator()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> FrameMesh(TEXT("/Game/Art/MineElevator/SM_MineWinch_Frame.SM_MineWinch_Frame"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PulleyMesh(TEXT("/Game/Art/MineElevator/SM_MineWinch_Pulley.SM_MineWinch_Pulley"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CableMesh(TEXT("/Game/Art/MineElevator/SM_MineWinch_Cable.SM_MineWinch_Cable"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CageAsset(TEXT("/Game/Art/MineElevator/SM_MineElevator_Cage.SM_MineElevator_Cage"));

	static ConstructorHelpers::FObjectFinder<USoundBase> MoveSfx(TEXT("/Game/Audio/Environment/SFX_Mine_WinchMove.SFX_Mine_WinchMove"));
	if (MoveSfx.Succeeded()) { WinchMoveSound = MoveSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> BellSfx(TEXT("/Game/Audio/Environment/SFX_Mine_ElevatorBell.SFX_Mine_ElevatorBell"));
	if (BellSfx.Succeeded()) { ElevatorBellSound = BellSfx.Object; }

	// 1) Overhead A-Frame Winch + Turquoise Oil-Barrel Counterweight
	WinchFrameMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WinchFrameMesh"));
	WinchFrameMesh->SetupAttachment(RootScene);
	WinchFrameMesh->SetRelativeLocation(FVector(0.f, 0.f, WinchBaseOffsetZ));
	if (FrameMesh.Succeeded()) { WinchFrameMesh->SetStaticMesh(FrameMesh.Object); }

	// 2) Separate Spinning Pulley Wheel + Gear (axle at Z = WinchBaseOffsetZ + 235cm)
	WinchPulleyMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WinchPulleyMesh"));
	WinchPulleyMesh->SetupAttachment(RootScene);
	WinchPulleyMesh->SetRelativeLocation(FVector(0.f, 0.f, WinchBaseOffsetZ + 235.f));
	WinchPulleyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (PulleyMesh.Succeeded()) { WinchPulleyMesh->SetStaticMesh(PulleyMesh.Object); }

	// 3) Dynamic Stretching Braided Steel Cable (from pulley axle straight down to cage hook)
	WinchCableMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WinchCableMesh"));
	WinchCableMesh->SetupAttachment(RootScene);
	WinchCableMesh->SetRelativeLocation(FVector(0.f, 0.f, WinchBaseOffsetZ + 235.f));
	WinchCableMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (CableMesh.Succeeded()) { WinchCableMesh->SetStaticMesh(CableMesh.Object); }

	// 4) Walkable Concept A Mine Elevator Cage
	CageMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CageMesh"));
	CageMesh->SetupAttachment(RootScene);
	CageMesh->SetRelativeLocation(FVector::ZeroVector);
	CageMesh->SetMobility(EComponentMobility::Movable);
	if (CageAsset.Succeeded()) { CageMesh->SetStaticMesh(CageAsset.Object); }

	// 5) Warm Yellow Caged Work Lamp inside ceiling
	CageWorkLamp = CreateDefaultSubobject<UPointLightComponent>(TEXT("CageWorkLamp"));
	CageWorkLamp->SetupAttachment(CageMesh);
	CageWorkLamp->SetRelativeLocation(FVector(-35.f, 0.f, 225.f));
	CageWorkLamp->SetLightColor(FLinearColor(1.0f, 0.78f, 0.35f));
	CageWorkLamp->SetIntensity(3600.f);
	CageWorkLamp->SetAttenuationRadius(480.f);
	CageWorkLamp->SetCastShadows(false);

	// 6) Interact Trigger Box inside the cage (lever & depth dial)
	CageInteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("CageInteractBox"));
	CageInteractBox->SetupAttachment(CageMesh);
	CageInteractBox->SetBoxExtent(FVector(120.f, 120.f, 130.f));
	CageInteractBox->SetRelativeLocation(FVector(0.f, 0.f, 135.f));
	CageInteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	CageInteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	CageInteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
}

void AMineElevator::BeginPlay()
{
	Super::BeginPlay();

	CurrentCageZ = -static_cast<float>(TargetFloor) * FloorSpacingCm;
	if (CageMesh)
	{
		CageMesh->SetRelativeLocation(FVector(0.f, 0.f, CurrentCageZ));
	}
	UpdateCableAndPulleyVisuals(0.f);
}

void AMineElevator::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineElevator, TargetFloor);
	DOREPLIFETIME(AMineElevator, MaxUnlockedFloor);
}

void AMineElevator::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const float DesiredZ = -static_cast<float>(TargetFloor) * FloorSpacingCm;
	const float PrevZ = CurrentCageZ;

	if (!FMath::IsNearlyEqual(CurrentCageZ, DesiredZ, 0.5f))
	{
		CurrentCageZ = FMath::FInterpConstantTo(CurrentCageZ, DesiredZ, DeltaSeconds, TravelSpeedCmPerSec);
		if (CageMesh)
		{
			CageMesh->SetRelativeLocation(FVector(0.f, 0.f, CurrentCageZ));
		}
		UpdateCableAndPulleyVisuals(CurrentCageZ - PrevZ);
		bWasMovingLastTick = true;
	}
	else if (bWasMovingLastTick)
	{
		bWasMovingLastTick = false;
		CurrentCageZ = DesiredZ;
		if (CageMesh)
		{
			CageMesh->SetRelativeLocation(FVector(0.f, 0.f, CurrentCageZ));
		}
		UpdateCableAndPulleyVisuals(0.f);
		if (HasAuthority())
		{
			Multicast_PlayWinchSFX(true);
		}
	}
}

void AMineElevator::UpdateCableAndPulleyVisuals(float DeltaZ)
{
	const float PulleyAxleZ = WinchBaseOffsetZ + 235.f;
	const float CageHookZ = CurrentCageZ + 352.f; // Top shackle of 3.60m cage
	const float CableLenCm = FMath::Max(20.f, PulleyAxleZ - CageHookZ);

	if (WinchCableMesh)
	{
		// SM_MineWinch_Cable is 100cm (1.0m) tall from Z=0 to Z=-100
		WinchCableMesh->SetRelativeLocation(FVector(0.f, 0.f, PulleyAxleZ));
		WinchCableMesh->SetRelativeScale3D(FVector(1.f, 1.f, CableLenCm / 100.f));
	}

	if (WinchPulleyMesh && !FMath::IsNearlyZero(DeltaZ))
	{
		// Rotate pulley wheel proportional to cable travel (circumference = 2 * PI * 55cm)
		const float DeltaDeg = (DeltaZ / (2.f * PI * 55.f)) * 360.f;
		PulleySpinAngleDeg += DeltaDeg;
		WinchPulleyMesh->SetRelativeRotation(FRotator(PulleySpinAngleDeg, 0.f, 0.f));
	}
}

void AMineElevator::UnlockFloor(int32 NewFloorIndex)
{
	if (!HasAuthority())
	{
		return;
	}
	MaxUnlockedFloor = FMath::Max(MaxUnlockedFloor, NewFloorIndex);
}

void AMineElevator::CommandMoveToFloor(int32 DesiredFloor)
{
	if (!HasAuthority())
	{
		return;
	}
	const int32 Clamped = FMath::Clamp(DesiredFloor, 0, MaxUnlockedFloor);
	if (Clamped != TargetFloor)
	{
		TargetFloor = Clamped;
		Multicast_PlayWinchSFX(false);
	}
}

void AMineElevator::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority())
	{
		return;
	}

	const int32 NextFloor = (MaxUnlockedFloor > 0) ? ((TargetFloor + 1) % (MaxUnlockedFloor + 1)) : 0;
	CommandMoveToFloor(NextFloor);

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		if (NextFloor == 0)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Asansor YUKARI cikiyor -> Giris Kati (Oda 1)")));
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Asansor ASAGI iniyor -> Kat %d"), NextFloor)));
		}
	}
}

FText AMineElevator::GetInteractPrompt_Implementation() const
{
	const int32 NextFloor = (MaxUnlockedFloor > 0) ? ((TargetFloor + 1) % (MaxUnlockedFloor + 1)) : 0;
	if (NextFloor == 0)
	{
		return FText::FromString(TEXT("[E] Asansor Kolu: Yukari Cik (Giris Kati)"));
	}
	return FText::FromString(FString::Printf(TEXT("[E] Asansor Kolu: Asagi In (Kat %d / %d)"), NextFloor, MaxUnlockedFloor));
}

void AMineElevator::Multicast_PlayWinchSFX_Implementation(bool bArrivedBell)
{
	USoundBase* Sfx = bArrivedBell ? ElevatorBellSound.Get() : WinchMoveSound.Get();
	if (Sfx && GetWorld())
	{
		const FVector PlayLoc = CageMesh ? CageMesh->GetComponentLocation() + FVector(0.f, 0.f, 150.f) : GetActorLocation();
		UGameplayStatics::PlaySoundAtLocation(this, Sfx, PlayLoc, 1.0f, 1.0f);
	}
}
