#include "WorkStations/MineElevator.h"
#include "WorkStations/VoxelMineGrid.h"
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
#include "EngineUtils.h"
#include "UObject/ConstructorHelpers.h"
#include "Net/UnrealNetwork.h"
#include "Engine/OverlapResult.h"

// ============================================================================
// AMineShaftRockLayer (Exact 259cm x 259cm Cage-Width Diggable Rock Plug)
// ============================================================================

AMineShaftRockLayer::AMineShaftRockLayer()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = false;

	RockMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RockMesh"));
	RootComponent = RockMesh;
	RockMesh->SetCollisionProfileName(TEXT("BlockAll"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> RockAsset(TEXT("/Game/Art/MineElevator/SM_ShaftRock_Plug.SM_ShaftRock_Plug"));
	if (RockAsset.Succeeded())
	{
		RockMesh->SetStaticMesh(RockAsset.Object);
	}

	// Exact cage-width dig hitbox (259cm x 259cm x 125cm, strictly matching SM_MineElevator_Cage footprint!)
	DigBoundsBox = CreateDefaultSubobject<UBoxComponent>(TEXT("DigBoundsBox"));
	DigBoundsBox->SetupAttachment(RockMesh);
	DigBoundsBox->SetBoxExtent(FVector(129.5f, 129.5f, 62.5f));
	DigBoundsBox->SetRelativeLocation(FVector(0.f, 0.f, -62.5f));
	DigBoundsBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	DigBoundsBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	DigBoundsBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	static ConstructorHelpers::FObjectFinder<USoundBase> HitSfx(TEXT("/Game/Audio/Environment/SFX_Mine_PickHit.SFX_Mine_PickHit"));
	if (HitSfx.Succeeded()) { PickHitSound = HitSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> BreakSfx(TEXT("/Game/Audio/Environment/SFX_Mine_RockBreak.SFX_Mine_RockBreak"));
	if (BreakSfx.Succeeded()) { RockBreakSound = BreakSfx.Object; }
}

void AMineShaftRockLayer::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		MaxHealth = 6 + (LayerIndex / 2) * 2;
		CurrentHealth = MaxHealth;
	}
	RefreshRockVisuals();
}

void AMineShaftRockLayer::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineShaftRockLayer, CurrentHealth);
	DOREPLIFETIME(AMineShaftRockLayer, bIsBroken);
}

void AMineShaftRockLayer::OnRep_RockState()
{
	RefreshRockVisuals();
}

void AMineShaftRockLayer::RefreshRockVisuals()
{
	if (!RockMesh)
	{
		return;
	}

	if (bIsBroken)
	{
		RockMesh->SetVisibility(false, true);
		RockMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (DigBoundsBox)
		{
			DigBoundsBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
	}
	else
	{
		RockMesh->SetVisibility(true, true);
		RockMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		// Visually erode/sink the top of the rock slab slightly as it takes pickaxe hits!
		const float DamageRatio = (MaxHealth > 0) ? (1.f - (static_cast<float>(CurrentHealth) / static_cast<float>(MaxHealth))) : 0.f;
		const float ScaleZ = FMath::Lerp(1.0f, 0.55f, DamageRatio);
		RockMesh->SetRelativeScale3D(FVector(1.f, 1.f, ScaleZ));
	}
}

void AMineShaftRockLayer::ApplyPickaxeHit(ACH_Prisoner* Miner, const FVector& HitLocation)
{
	if (!HasAuthority() || bIsBroken || !Miner)
	{
		return;
	}

	// Strictly enforce that the hit is inside the elevator's exact footprint width (259cm x 259cm)!
	const FVector LocalHit = GetActorTransform().InverseTransformPosition(HitLocation);
	if (FMath::Abs(LocalHit.X) > FootprintHalfExtentCm.X + 18.f || FMath::Abs(LocalHit.Y) > FootprintHalfExtentCm.Y + 18.f)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Sadece asansor tabani genisligi icinde asagi kazabilirsin!")), ENotifySeverity::Warning);
		}
		return;
	}

	CurrentHealth = FMath::Max(0, CurrentHealth - 1);
	const bool bJustBroke = (CurrentHealth <= 0);
	if (bJustBroke)
	{
		bIsBroken = true;
	}

	RefreshRockVisuals();
	Multicast_PlayRockHitFX(HitLocation, bJustBroke);

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController());

	if (bJustBroke)
	{
		// Award Stone for daily quota + escalating chance of Contraband Volcanic Gems on deeper layers!
		if (UCOMP_PrisonerStash* Stash = Miner->GetStashComponent())
		{
			FInventoryItemData StoneItem;
			StoneItem.ItemId = FName(TEXT("Stone"));
			StoneItem.DisplayName = FText::FromString(TEXT("Tas"));
			StoneItem.Category = EItemCategory::LegalQuota;
			StoneItem.BaseValue = 12;
			StoneItem.QuotaValue = 1;
			StoneItem.Quantity = 2 + (LayerIndex / 3);
			Stash->AddLegalItem(StoneItem);

			// Deeper layers have higher chance of rare contraband gems!
			const float GemChance = FMath::Clamp(0.10f + (LayerIndex * 0.12f), 0.10f, 0.80f);
			if (FMath::FRand() < GemChance)
			{
				FInventoryItemData GemItem;
				const bool bDiamond = (LayerIndex >= 4);
				GemItem.ItemId = bDiamond ? FName(TEXT("VolcanoDiamond")) : FName(TEXT("MineRuby"));
				GemItem.DisplayName = FText::FromString(bDiamond ? TEXT("Volkan Elmasi") : TEXT("Maden Yakutu"));
				GemItem.Category = EItemCategory::Contraband;
				GemItem.BaseValue = bDiamond ? 360 : 190;
				GemItem.QuotaValue = 0;
				GemItem.Quantity = 1;
				// F4-10: Route elevator contraband gems through the guard/stash choice prompt.
				if (PC)
				{
					PC->OfferContrabandFind(GemItem, this);
				}
				else
				{
					Stash->AddContrabandItem(GemItem);
				}
			}
			else if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Katman %d kazildi! +%d Tas! Asansor artik %.1fm asagi inebilir!"), LayerIndex + 1, StoneItem.Quantity, (LayerIndex + 1) * (SlabThicknessCm / 100.f))), ENotifySeverity::Success);
			}
		}

		if (LinkedElevator)
		{
			LinkedElevator->AddDugDepthCm(SlabThicknessCm);
		}
	}
	else if (PC)
	{
		PC->Client_ShowWorkProgress(FText::FromString(FString::Printf(TEXT("TABAN %d / %d"), MaxHealth - CurrentHealth, MaxHealth)), MaxHealth > 0 ? static_cast<float>(MaxHealth - CurrentHealth) / MaxHealth : 0.f);
	}
}

void AMineShaftRockLayer::Multicast_PlayRockHitFX_Implementation(const FVector& HitLocation, bool bShattered)
{
	if (!GetWorld())
	{
		return;
	}
	if (PickHitSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, PickHitSound, HitLocation, 1.0f, FMath::FRandRange(0.90f, 1.12f));
	}
	if (bShattered && RockBreakSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, RockBreakSound, GetActorLocation(), 1.0f, 1.0f);
	}
}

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
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ahsap parca takmak icin sepetinde 1 ODUN olmali! (Ormandan kes)")), ENotifySeverity::Warning);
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
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Kat %d Ahsap Iskeleti TAMAMLANDI! Asansor artik bu kata inebilir!"), FloorIndex)), ENotifySeverity::Success);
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
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(30.f);
	PrimaryActorTick.bCanEverTick = true;
	// G-05: the cage moves before physics, so riders standing on it (their MovementBase) follow it the same frame
	PrimaryActorTick.TickGroup = TG_PrePhysics;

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

	// 4.5) Hinged Solid Armored Floor Hatch mounted flush atop the 136x136cm cage floor opening (Z=24.5cm clears perimeter collar cleanly)
	static ConstructorHelpers::FObjectFinder<UStaticMesh> HatchAsset(TEXT("/Game/Art/MineElevator/SM_MineElevator_FloorHatch.SM_MineElevator_FloorHatch"));
	FloorHatchMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FloorHatchMesh"));
	FloorHatchMesh->SetupAttachment(CageMesh);
	FloorHatchMesh->SetRelativeLocation(FVector(-72.f, 0.f, 24.5f));
	FloorHatchMesh->SetRelativeRotation(FRotator::ZeroRotator);
	FloorHatchMesh->SetMobility(EComponentMobility::Movable);
	FloorHatchMesh->SetCollisionProfileName(TEXT("BlockAll"));
	if (HatchAsset.Succeeded()) { FloorHatchMesh->SetStaticMesh(HatchAsset.Object); }

	// 5) Warm Yellow Caged Work Lamp inside ceiling
	CageWorkLamp = CreateDefaultSubobject<UPointLightComponent>(TEXT("CageWorkLamp"));
	CageWorkLamp->SetupAttachment(CageMesh);
	CageWorkLamp->SetRelativeLocation(FVector(-35.f, 0.f, 225.f));
	CageWorkLamp->SetLightColor(FLinearColor(1.0f, 0.78f, 0.35f));
	CageWorkLamp->SetIntensity(3600.f);
	CageWorkLamp->SetAttenuationRadius(480.f);
	CageWorkLamp->SetCastShadows(false);

	// 6) Interact Trigger Box placed slightly BEHIND the 4 button fronts (buttons sit at X=-97.5 facing +X)
	//    so direct crosshair traces hit the exact 3D button mesh first instead of getting swallowed by the box!
	CageInteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("CageInteractBox"));
	CageInteractBox->SetupAttachment(CageMesh);
	CageInteractBox->SetBoxExtent(FVector(3.f, 24.f, 24.f));
	CageInteractBox->SetRelativeLocation(FVector(-101.f, 0.f, 116.f));
	CageInteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	CageInteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	CageInteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	// 7) 4 Modeled 3D Chevron Buttons mounted directly over the 4 exact Tripo panel sockets (facing +X into cage)
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Up1Mesh(TEXT("/Game/Art/MineElevator/SM_ElevatorBtn_Up1.SM_ElevatorBtn_Up1"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Down1Mesh(TEXT("/Game/Art/MineElevator/SM_ElevatorBtn_Down1.SM_ElevatorBtn_Down1"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> UpTopMesh(TEXT("/Game/Art/MineElevator/SM_ElevatorBtn_UpTop.SM_ElevatorBtn_UpTop"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> DownBotMesh(TEXT("/Game/Art/MineElevator/SM_ElevatorBtn_DownBot.SM_ElevatorBtn_DownBot"));

	auto SetupBtn = [this](const TCHAR* CompName, UStaticMesh* Mesh, const FVector& Loc) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* B = CreateDefaultSubobject<UStaticMeshComponent>(CompName);
		B->SetupAttachment(CageMesh);
		B->SetRelativeLocation(Loc);
		B->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		B->SetCollisionResponseToAllChannels(ECR_Ignore);
		B->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		if (Mesh) { B->SetStaticMesh(Mesh); }
		return B;
	};

	// Exact measured socket coordinates on SM_MineElevator_Cage (X=-97.5 so 5.6cm deep bezel swallows bumps cleanly!)
	ButtonBaseLocs[0] = FVector(-97.5f,  9.3f, 126.6f); // 0: Sol Ust  (^   1 Kat Yukari)
	ButtonBaseLocs[1] = FVector(-97.5f,  9.3f, 105.5f); // 1: Sol Alt  (v   1 Kat Asagi)
	ButtonBaseLocs[2] = FVector(-97.5f, -9.3f, 126.6f); // 2: Sag Ust  (^^^ En Yukari / Zemin)
	ButtonBaseLocs[3] = FVector(-97.5f, -9.3f, 105.5f); // 3: Sag Alt  (vvv En Asagi)

	Btn_Up1     = SetupBtn(TEXT("Btn_Up1"),     Up1Mesh.Object,     ButtonBaseLocs[0]);
	Btn_Down1   = SetupBtn(TEXT("Btn_Down1"),   Down1Mesh.Object,   ButtonBaseLocs[1]);
	Btn_UpTop   = SetupBtn(TEXT("Btn_UpTop"),   UpTopMesh.Object,   ButtonBaseLocs[2]);
	Btn_DownBot = SetupBtn(TEXT("Btn_DownBot"), DownBotMesh.Object, ButtonBaseLocs[3]);
}

void AMineElevator::BeginPlay()
{
	Super::BeginPlay();

	CurrentCageZ = TargetCageZ;
	if (CageMesh)
	{
		CageMesh->SetRelativeLocation(FVector(0.f, 0.f, CurrentCageZ));
	}
	if (HasAuthority())
	{
		SetHatchPawnCollisionSolid(!bIsHatchOpen);
		InitialCageZ = CurrentCageZ;
	}
	else
	{
		OnRep_HatchCollision();
	}
	HatchOpenAlpha = bIsHatchOpen ? 1.f : 0.f;
	if (FloorHatchMesh)
	{
		FloorHatchMesh->SetRelativeRotation(FRotator(HatchOpenAlpha * 88.f, 0.f, 0.f));
	}
	UpdateCableAndPulleyVisuals(0.f);
}

void AMineElevator::OnRep_InitialCageZ()
{
	CurrentCageZ = InitialCageZ;
	if (CageMesh)
	{
		CageMesh->SetRelativeLocation(FVector(0.f, 0.f, CurrentCageZ));
	}
	UpdateCableAndPulleyVisuals(0.f);
}

void AMineElevator::OnRep_HatchCollision()
{
	SetHatchPawnCollisionSolid(bHatchCollisionSolid);
}

void AMineElevator::SetHatchPawnCollisionSolid(bool bSolid)
{
	bHatchCollisionSolid = bSolid;
	if (!FloorHatchMesh)
	{
		return;
	}
	if (bSolid)
	{
		FloorHatchMesh->SetCollisionProfileName(TEXT("BlockAll"));
	}
	else
	{
		// Keep ECC_Visibility blocking so players can still aim and press [E] to close,
		// while ignoring Pawn/Physics so swinging hatch NEVER flings players through the cage!
		FloorHatchMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		FloorHatchMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
		FloorHatchMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	}
}

void AMineElevator::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineElevator, TargetFloor);
	DOREPLIFETIME(AMineElevator, MaxUnlockedFloor);
	DOREPLIFETIME(AMineElevator, DugDepthCm);
	DOREPLIFETIME(AMineElevator, TargetCageZ);
	DOREPLIFETIME(AMineElevator, bIsHatchOpen);
	DOREPLIFETIME_CONDITION(AMineElevator, InitialCageZ, COND_InitialOnly);
	DOREPLIFETIME_CONDITION_NOTIFY(AMineElevator, bHatchCollisionSolid, COND_None, REPNOTIFY_Always);
}

void AMineElevator::OnRep_HatchState()
{
	// Immediately drop Pawn collision when opening (or keep non-solid while closing back down)
	if (bIsHatchOpen)
	{
		SetHatchPawnCollisionSolid(false);
	}
}

void AMineElevator::FindPawnsInHatchOpening(TArray<APawn*>& OutPawns) const
{
	OutPawns.Reset();
	if (!FloorHatchMesh || !GetWorld())
	{
		return;
	}
	FCollisionObjectQueryParams PawnObjParams;
	PawnObjParams.AddObjectTypesToQuery(ECC_Pawn);
	// The box the hatch always tested before turning solid finds who is near the opening. G-05: a capsule only touching
	// the edge stands on the cage floor (the cage is 259 cm, the opening 128, so a rider anywhere touches it); only a
	// pawn whose centre is over the opening would end up inside the hatch.
	const FVector OpeningCenter = FloorHatchMesh->GetComponentTransform().TransformPosition(FVector(72.f, 0.f, 3.f));
	const FQuat HatchQuat = FloorHatchMesh->GetComponentQuat();
	TArray<FOverlapResult> Hits;
	GetWorld()->OverlapMultiByObjectType(Hits, OpeningCenter, HatchQuat, PawnObjParams, FCollisionShape::MakeBox(FVector(64.f, 64.f, 18.f)));
	for (const FOverlapResult& Hit : Hits)
	{
		APawn* Pawn = Cast<APawn>(Hit.GetActor());
		if (!Pawn)
		{
			continue;
		}
		const FVector Local = HatchQuat.UnrotateVector(Pawn->GetActorLocation() - OpeningCenter);
		if (FMath::Abs(Local.X) < HatchOpeningHalfCm && FMath::Abs(Local.Y) < HatchOpeningHalfCm)
		{
			OutPawns.AddUnique(Pawn);
		}
	}
}

void AMineElevator::RequestCageMove(float NewCageZ, int32 NewFloor)
{
	if (!HasAuthority())
	{
		return;
	}
	if (!bIsHatchOpen && bHatchCollisionSolid)
	{
		bMovePending = false;
		StartCageMove(NewCageZ, NewFloor);
		return;
	}
	// G-05: the cage does not leave with a hole in its floor. Shut the hatch first; Tick starts the move once the
	// hatch is down and solid under the riders.
	if (bIsHatchOpen)
	{
		bIsHatchOpen = false;
		OnRep_HatchState();
	}
	if (!bMovePending)
	{
		PendingSince = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	}
	bMovePending = true;
	PendingCageZ = NewCageZ;
	PendingFloor = NewFloor;
}

void AMineElevator::StartCageMove(float NewCageZ, int32 NewFloor)
{
	TargetFloor = NewFloor;
	if (!FMath::IsNearlyEqual(NewCageZ, TargetCageZ, 1.f))
	{
		TargetCageZ = NewCageZ;
		Multicast_PlayWinchSFX(false);
	}
}

void AMineElevator::NudgePawnsOffHatch()
{
	TArray<APawn*> Pawns;
	FindPawnsInHatchOpening(Pawns);
	if (!FloorHatchMesh)
	{
		return;
	}
	const FVector OpeningCenter = FloorHatchMesh->GetComponentTransform().TransformPosition(FVector(72.f, 0.f, 0.f));
	const FQuat HatchQuat = FloorHatchMesh->GetComponentQuat();
	for (APawn* Pawn : Pawns)
	{
		// Out to the solid ring of the cage floor, across the nearer edge of the opening
		FVector Local = HatchQuat.UnrotateVector(Pawn->GetActorLocation() - OpeningCenter);
		const bool bAlongX = FMath::Abs(Local.X) >= FMath::Abs(Local.Y);
		FVector::FReal& Axis = bAlongX ? Local.X : Local.Y;
		Axis = (Axis >= 0.f ? 1.f : -1.f) * NudgedRiderOffsetCm;
		Local.Z = 0.f;
		FVector Spot = OpeningCenter + HatchQuat.RotateVector(Local);
		Spot.Z = FMath::Max(Pawn->GetActorLocation().Z, OpeningCenter.Z + 100.f);
		Pawn->TeleportTo(Spot, Pawn->GetActorRotation(), false, true);
	}
}

void AMineElevator::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Animate hinged floor hatch smoothly swinging open (+88 deg Pitch up) or shut (0 deg)
	const float TargetHatchAlpha = bIsHatchOpen ? 1.f : 0.f;
	if (!FMath::IsNearlyEqual(HatchOpenAlpha, TargetHatchAlpha, 0.002f))
	{
		HatchOpenAlpha = FMath::FInterpTo(HatchOpenAlpha, TargetHatchAlpha, DeltaSeconds, 7.f);
		if (FloorHatchMesh)
		{
			FloorHatchMesh->SetRelativeRotation(FRotator(HatchOpenAlpha * 88.f, 0.f, 0.f));
		}
	}
	else if (FloorHatchMesh && HatchOpenAlpha != TargetHatchAlpha)
	{
		HatchOpenAlpha = TargetHatchAlpha;
		FloorHatchMesh->SetRelativeRotation(FRotator(HatchOpenAlpha * 88.f, 0.f, 0.f));
	}

	// Restore solid walkable collision ONLY once hatch is completely flat shut and no pawn overlaps the opening.
	// G-05: the server decides and sends it (bHatchCollisionSolid), so every machine gets its floor back together.
	if (HasAuthority() && !bIsHatchOpen && HatchOpenAlpha <= 0.02f && !bHatchCollisionSolid && FloorHatchMesh && GetWorld())
	{
		TArray<APawn*> InOpening;
		FindPawnsInHatchOpening(InOpening);
		if (InOpening.Num() == 0)
		{
			SetHatchPawnCollisionSolid(true);
		}
		else if (bMovePending && GetWorld()->GetTimeSeconds() - PendingSince > 1.5)
		{
			// Somebody stands where the hatch goes and the cage is waiting: step them aside onto the cage floor
			NudgePawnsOffHatch();
		}
	}

	// G-05: a move asked for while the hatch was open starts now that the hatch is a floor again
	if (HasAuthority() && bMovePending && !bIsHatchOpen && bHatchCollisionSolid)
	{
		bMovePending = false;
		StartCageMove(PendingCageZ, PendingFloor);
	}
	if (HasAuthority())
	{
		InitialCageZ = CurrentCageZ;
	}

	// Animate tactile button push-in / spring-back on the 4 control buttons
	UStaticMeshComponent* Btns[4] = { Btn_Up1.Get(), Btn_Down1.Get(), Btn_UpTop.Get(), Btn_DownBot.Get() };
	for (int32 i = 0; i < 4; ++i)
	{
		if (ButtonPressTimers[i] > 0.f)
		{
			ButtonPressTimers[i] = FMath::Max(0.f, ButtonPressTimers[i] - DeltaSeconds);
			if (Btns[i])
			{
				const float Alpha = FMath::Sin((ButtonPressTimers[i] / 0.22f) * PI);
				Btns[i]->SetRelativeLocation(ButtonBaseLocs[i] + FVector(-2.5f * Alpha, 0.f, 0.f));
			}
		}
	}

	const float DesiredZ = TargetCageZ;
	const float PrevZ = CurrentCageZ;

	// F4-04: riders are not moved by hand any more. The cage floor (CageMesh and the hatch) is their MovementBase:
	// the character movement follows the moving base itself (ticking after this actor), and over the network
	// the position is sent relative to the cage, so the server and the client agree while it moves.
	if (!FMath::IsNearlyEqual(CurrentCageZ, DesiredZ, 0.5f))
	{
		CurrentCageZ = FMath::FInterpConstantTo(CurrentCageZ, DesiredZ, DeltaSeconds, TravelSpeedCmPerSec);
		const float StepDeltaZ = CurrentCageZ - PrevZ;
		if (CageMesh)
		{
			CageMesh->SetRelativeLocation(FVector(0.f, 0.f, CurrentCageZ));
		}
		UpdateCableAndPulleyVisuals(StepDeltaZ);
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
	UpdateRiderRockPassThrough(bWasMovingLastTick);
}

void AMineElevator::UpdateRiderRockPassThrough(bool bCageMoving)
{
	AActor* Rock = LinkedVoxelMine.Get();
	if (!Rock && (bCageMoving || RidersPassingRock.Num() > 0) && GetWorld())
	{
		for (TActorIterator<AVoxelMineGrid> It(GetWorld()); It; ++It)
		{
			if (It->LinkedElevator == this)
			{
				Rock = *It;
				break;
			}
		}
	}
	TArray<APawn*> Inside;
	if (bCageMoving && Rock && CageMesh && GetWorld())
	{
		// The cage is 259 cm square; a rider is anyone standing on its floor or just above it
		const FTransform CageXf = CageMesh->GetComponentTransform();
		for (TActorIterator<APawn> It(GetWorld()); It; ++It)
		{
			const FVector Local = CageXf.InverseTransformPosition(It->GetActorLocation());
			if (FMath::Abs(Local.X) < 130.f && FMath::Abs(Local.Y) < 130.f && Local.Z > -40.f && Local.Z < 300.f)
			{
				Inside.Add(*It);
			}
		}
	}
	for (int32 i = RidersPassingRock.Num() - 1; i >= 0; --i)
	{
		APawn* Rider = RidersPassingRock[i].Get();
		if (!Rider || !Inside.Contains(Rider))
		{
			if (Rider && Rock)
			{
				if (UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(Rider->GetRootComponent()))
				{
					Body->IgnoreActorWhenMoving(Rock, false);
				}
			}
			RidersPassingRock.RemoveAt(i);
		}
	}
	for (APawn* Rider : Inside)
	{
		if (!RidersPassingRock.Contains(Rider))
		{
			if (UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(Rider->GetRootComponent()))
			{
				Body->IgnoreActorWhenMoving(Rock, true);
				RidersPassingRock.Add(Rider);
			}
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

void AMineElevator::AddDugDepthCm(float ExtraDepthCm)
{
	if (!HasAuthority() || ExtraDepthCm <= 0.f)
	{
		return;
	}
	DugDepthCm += ExtraDepthCm;
	// Lower the cage onto the freshly dug floor (G-05: once the hatch is shut under the riders)
	RequestCageMove(-DugDepthCm, TargetFloor);
}

bool AMineElevator::DigRockUnderCage(ACH_Prisoner* Miner, const FVector& HitLocation)
{
	if (!HasAuthority() || !Miner || !GetWorld())
	{
		return false;
	}

	if (!bIsHatchOpen)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Asagiyi kazmak icin once [E] ile zemin kapagini ac!")), ENotifySeverity::Warning);
		}
		return false;
	}

	// Priority 1: Dig the center elevator shaft column (4,4) of the linked 9x9x3 VoxelMineGrid!
	if (LinkedVoxelMine)
	{
		return LinkedVoxelMine->DigNextShaftBlockUnderElevator(Miner);
	}

	// Fallback: Find the highest unbroken AMineShaftRockLayer directly beneath this elevator
	AMineShaftRockLayer* TopLayer = nullptr;
	int32 BestLayerIdx = INT32_MAX;
	for (TActorIterator<AMineShaftRockLayer> It(GetWorld()); It; ++It)
	{
		AMineShaftRockLayer* Layer = *It;
		if (Layer && !Layer->IsBroken() && (Layer->LinkedElevator == this || FVector::Dist2D(Layer->GetActorLocation(), GetActorLocation()) < 160.f))
		{
			if (Layer->LayerIndex < BestLayerIdx)
			{
				BestLayerIdx = Layer->LayerIndex;
				TopLayer = Layer;
			}
		}
	}

	if (TopLayer)
	{
		// Pass a point centered inside the elevator footprint so downward digging through the floor grate always registers
		const FVector UnderCagePt(GetActorLocation().X, GetActorLocation().Y, TopLayer->GetActorLocation().Z);
		TopLayer->ApplyPickaxeHit(Miner, UnderCagePt);
		return true;
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("En derin maden tabanina ulastin!")));
	}
	return false;
}

void AMineElevator::CommandMoveToFloor(int32 DesiredFloor)
{
	if (!HasAuthority())
	{
		return;
	}
	const int32 Clamped = FMath::Clamp(DesiredFloor, 0, MaxUnlockedFloor);
	const float MaxAllowedDepth = FMath::Max(DugDepthCm, 0.f);
	const float DesiredZ = -FMath::Min(static_cast<float>(Clamped) * FloorSpacingCm, MaxAllowedDepth);
	if (!FMath::IsNearlyEqual(DesiredZ, bMovePending ? PendingCageZ : TargetCageZ, 1.f))
	{
		RequestCageMove(DesiredZ, Clamped);
	}
}

void AMineElevator::BuildValidFloorStops(TArray<float>& OutStops) const
{
	OutStops.Reset();
	OutStops.Add(0.f); // Floor 0 = Zemin (Oda 1)
	for (int32 Floor = 1; Floor <= 3; ++Floor)
	{
		const float LayerZ = Floor * FloorSpacingCm;
		if (DugDepthCm >= LayerZ - 10.f)
		{
			OutStops.Add(-LayerZ);
		}
	}
	if (DugDepthCm > 10.f && FMath::Abs(OutStops.Last() - (-DugDepthCm)) > 30.f)
	{
		OutStops.Add(-DugDepthCm);
	}
}

int32 AMineElevator::ResolveAimedButton(AController* Interactor) const
{
	UStaticMeshComponent* Btns[4] = { Btn_Up1.Get(), Btn_Down1.Get(), Btn_UpTop.Get(), Btn_DownBot.Get() };
	if (!Interactor || !GetWorld())
	{
		return 0;
	}

	FVector ViewLoc;
	FRotator ViewRot;
	Interactor->GetPlayerViewPoint(ViewLoc, ViewRot);
	const FVector ViewDir = ViewRot.Vector();

	// 1) Direct line trace against the 4 button meshes (ignore CageInteractBox so buttons are hit directly)
	FHitResult Hit;
	FCollisionQueryParams Params;
	if (APawn* P = Interactor->GetPawn()) { Params.AddIgnoredActor(P); }
	if (CageInteractBox) { Params.AddIgnoredComponent(CageInteractBox.Get()); }
	if (GetWorld()->LineTraceSingleByChannel(Hit, ViewLoc, ViewLoc + ViewDir * 350.f, ECC_Visibility, Params))
	{
		for (int32 i = 0; i < 4; ++i)
		{
			if (Hit.GetComponent() == Btns[i])
			{
				return i;
			}
		}
	}

	// 2) Closest button to the player's exact view ray (works cleanly from any angle inside the cage!)
	int32 BestIdx = 0;
	float BestRayDistSq = FLT_MAX;
	for (int32 i = 0; i < 4; ++i)
	{
		if (Btns[i])
		{
			const FVector ToBtn = Btns[i]->GetComponentLocation() - ViewLoc;
			const float Proj = FMath::Max(0.f, FVector::DotProduct(ToBtn, ViewDir));
			const FVector ClosestOnRay = ViewLoc + ViewDir * Proj;
			const float DSq = FVector::DistSquared(ClosestOnRay, Btns[i]->GetComponentLocation());
			if (DSq < BestRayDistSq)
			{
				BestRayDistSq = DSq;
				BestIdx = i;
			}
		}
	}
	return BestIdx;
}

void AMineElevator::Multicast_PressButtonAnim_Implementation(int32 ButtonIdx)
{
	if (ButtonIdx >= 0 && ButtonIdx < 4)
	{
		ButtonPressTimers[ButtonIdx] = 0.22f;
	}
}

bool AMineElevator::IsFloorHatchComponent(const UPrimitiveComponent* Comp) const
{
	return Comp != nullptr && Comp == FloorHatchMesh.Get();
}

bool AMineElevator::IsAimingAtFloorHatch(AController* Interactor) const
{
	if (!Interactor || !GetWorld() || !FloorHatchMesh)
	{
		return false;
	}

	FVector ViewLoc;
	FRotator ViewRot;
	Interactor->GetPlayerViewPoint(ViewLoc, ViewRot);
	const FVector ViewDir = ViewRot.Vector();

	FHitResult Hit;
	FCollisionQueryParams Params;
	if (APawn* P = Interactor->GetPawn()) { Params.AddIgnoredActor(P); }
	if (GetWorld()->LineTraceSingleByChannel(Hit, ViewLoc, ViewLoc + ViewDir * 350.f, ECC_Visibility, Params))
	{
		UPrimitiveComponent* HitComp = Hit.GetComponent();
		// Never hijack elevator button presses as floor hatch toggles!
		if (HitComp == Btn_Up1.Get() || HitComp == Btn_Down1.Get() || HitComp == Btn_UpTop.Get() || HitComp == Btn_DownBot.Get() || HitComp == CageInteractBox.Get())
		{
			return false;
		}
		if (HitComp == FloorHatchMesh.Get())
		{
			return true;
		}
	}

	// Only treat as hatch fallback when looking sharply straight down at the floor (> 53 deg down)
	return (ViewDir.Z < -0.80f && FVector::Dist2D(ViewLoc, GetActorLocation()) < 140.f);
}

FText AMineElevator::GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const
{
	if (HitComp == FloorHatchMesh.Get())
	{
		return FText::FromString(bIsHatchOpen ? TEXT("[E] Zemin Kapagini Kapat") : TEXT("[E] Zemin Kapagini Ac"));
	}
	if (HitComp == Btn_Up1.Get())
	{
		return FText::FromString(TEXT("[E] 1 Kat Yukari (^)"));
	}
	if (HitComp == Btn_Down1.Get())
	{
		return FText::FromString(TEXT("[E] 1 Kat Asagi (v)"));
	}
	if (HitComp == Btn_UpTop.Get())
	{
		return FText::FromString(TEXT("[E] En Yukari / Zemin (^^^)"));
	}
	if (HitComp == Btn_DownBot.Get())
	{
		return FText::FromString(TEXT("[E] En Asagi (vvv)"));
	}
	return GetInteractPrompt_Implementation();
}

void AMineElevator::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority())
	{
		return;
	}

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);

	if (IsAimingAtFloorHatch(Interactor))
	{
		// G-05: no hole in the floor while the cage travels or is about to
		if (!bIsHatchOpen && (bMovePending || !FMath::IsNearlyEqual(CurrentCageZ, TargetCageZ, 0.5f)))
		{
			if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Asansor hareket ederken zemin kapagi acilmaz.")), ENotifySeverity::Warning);
			}
			return;
		}
		bIsHatchOpen = !bIsHatchOpen;
		OnRep_HatchState();
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(bIsHatchOpen
				? TEXT("Zemin kapagi acildi! Asagi bakip [1] KAZMA ([R]) ile topragi kaz!")
				: TEXT("Zemin kapagi kapatildi.")));
		}
		return;
	}

	if (DugDepthCm <= 1.f)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Asagi inmek icin once [1] KAZMA ([R]) ile asansorun tabanini kaz!")), ENotifySeverity::Warning);
		}
		return;
	}

	TArray<float> Stops;
	BuildValidFloorStops(Stops);

	int32 CurIdx = 0;
	float BestDiff = FLT_MAX;
	for (int32 i = 0; i < Stops.Num(); ++i)
	{
		const float Diff = FMath::Abs((bMovePending ? PendingCageZ : TargetCageZ) - Stops[i]);
		if (Diff < BestDiff)
		{
			BestDiff = Diff;
			CurIdx = i;
		}
	}

	const int32 BtnIdx = ResolveAimedButton(Interactor);
	Multicast_PressButtonAnim(BtnIdx);

	int32 NextIdx = CurIdx;
	FString ActionMsg;

	switch (BtnIdx)
	{
	case 0: // Sol Ust (^): 1 Kat Yukari
		NextIdx = FMath::Max(0, CurIdx - 1);
		ActionMsg = (NextIdx == CurIdx) ? TEXT("Zaten en ust kattasin (Zemin)!")
		          : (NextIdx == 0)      ? TEXT("^ 1 Kat Yukari -> Zemin (Oda 1)")
		                                : FString::Printf(TEXT("^ 1 Kat Yukari -> Kat %d"), NextIdx);
		break;

	case 1: // Sol Alt (v): 1 Kat Asagi
		NextIdx = FMath::Min(Stops.Num() - 1, CurIdx + 1);
		ActionMsg = (NextIdx == CurIdx) ? TEXT("Zaten en asagi acik kattasin!")
		                                : FString::Printf(TEXT("v 1 Kat Asagi -> Kat %d"), NextIdx);
		break;

	case 2: // Sag Ust (^^^): En Yukari (Zemin / Oda 1)
		NextIdx = 0;
		ActionMsg = (CurIdx == 0) ? TEXT("Zaten Zemin kattasin (Oda 1)!")
		                          : TEXT("^^^ En Yukari -> Zemin (Oda 1)");
		break;

	case 3: // Sag Alt (vvv): En Asagi (En Derin Kat)
	default:
		NextIdx = Stops.Num() - 1;
		ActionMsg = (CurIdx == NextIdx) ? TEXT("Zaten en derin kattasin!")
		                                : FString::Printf(TEXT("vvv En Asagi -> Kat %d (-%.1f m)"), NextIdx, -Stops[NextIdx] / 100.f);
		break;
	}

	if (NextIdx != CurIdx)
	{
		// G-05: shut the hatch first; the cage leaves only once the hatch is a solid floor again
		RequestCageMove(Stops[NextIdx], NextIdx);
	}

	if (PC && !ActionMsg.IsEmpty())
	{
		PC->Client_ShowStatusMessage(FText::FromString(ActionMsg));
	}
}

FText AMineElevator::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Dugmeye Bas (^:1 Yukari | v:1 Asagi | ^^^:Zemin | vvv:En Alt)"));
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
