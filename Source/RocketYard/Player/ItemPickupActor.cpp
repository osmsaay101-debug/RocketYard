#include "Player/ItemPickupActor.h"
#include "AI_And_Events/CheckpointWall.h"
#include "WorkStations/CaveOddity.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYTrade.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// F7-08: every authored drop mesh, streamed once per run
	const TCHAR* const GAuthoredDropMeshes[] = {
		TEXT("/Game/Art/Fishing/SM_Item_FishMeat.SM_Item_FishMeat"),
		TEXT("/Game/Art/Fishing/SM_Item_Tallow.SM_Item_Tallow"),
		TEXT("/Game/Art/Fishing/SM_Catch_YellowBoot.SM_Catch_YellowBoot"),
		TEXT("/Game/Art/Fishing/SM_Catch_GoldNecklace.SM_Catch_GoldNecklace"),
		TEXT("/Game/Art/Fishing/SM_Fish_Snapper.SM_Fish_Snapper"),
		TEXT("/Game/Art/Fishing/SM_Fish_Mackerel.SM_Fish_Mackerel"),
	};
	TSharedPtr<FStreamableHandle> GAuthoredDropMeshesHandle;
}

AItemPickupActor::AItemPickupActor()
{
	bReplicates = true;
	SetReplicateMovement(true);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.25f;

	PickupCollision = CreateDefaultSubobject<USphereComponent>(TEXT("PickupCollision"));
	PickupCollision->InitSphereRadius(24.f);
	PickupCollision->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	PickupCollision->SetCollisionObjectType(ECC_PhysicsBody);
	PickupCollision->SetCollisionResponseToAllChannels(ECR_Block);
	PickupCollision->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	PickupCollision->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	PickupCollision->SetSimulatePhysics(true);
	PickupCollision->SetLinearDamping(1.2f);
	PickupCollision->SetAngularDamping(2.0f);
	RootComponent = PickupCollision;

	ItemMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ItemMesh"));
	ItemMesh->SetupAttachment(RootComponent);
	ItemMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ItemMesh->SetRelativeScale3D(FVector(0.32f, 0.32f, 0.24f));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> ShapeMatFinder(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	CubeMesh = CubeFinder.Object;
	CylinderMesh = CylinderFinder.Object;
	SphereMesh = SphereFinder.Object;
	BasicShapeMaterial = ShapeMatFinder.Object;
	if (CubeMesh)
	{
		ItemMesh->SetStaticMesh(CubeMesh);
	}
}

void AItemPickupActor::PreloadAuthoredMeshes()
{
	if (GAuthoredDropMeshesHandle.IsValid() || !UAssetManager::IsInitialized())
	{
		return;
	}
	TArray<FSoftObjectPath> Paths;
	for (const TCHAR* Path : GAuthoredDropMeshes)
	{
		Paths.Emplace(Path);
	}
	GAuthoredDropMeshesHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths, FStreamableDelegate(), FStreamableManager::AsyncLoadHighPriority, true);
}

void AItemPickupActor::BeginPlay()
{
	Super::BeginPlay();
	PreloadAuthoredMeshes();
	if (LifeSpanSeconds > 0.f)
	{
		SetLifeSpan(LifeSpanSeconds);
	}
}

void AItemPickupActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	SpawnAge += DeltaTime;

	// F4-11: Disable physics once the dropped item comes to rest so idle drops do not consume physics budget.
	if (HasAuthority() && !bPhysicsSettled && SpawnAge >= 1.5f && PickupCollision && PickupCollision->IsSimulatingPhysics())
	{
		if (GetVelocity().SizeSquared() < 25.f)
		{
			PickupCollision->SetSimulatePhysics(false);
			bPhysicsSettled = true;
		}
	}

	// F4-11: Blink during the final BlinkLeadSeconds before despawn.
	const float Remaining = GetLifeSpan();
	if (ItemMesh && Remaining > 0.f && Remaining <= BlinkLeadSeconds)
	{
		bBlinkVisible = !bBlinkVisible;
		ItemMesh->SetVisibility(bBlinkVisible);
	}
}

void AItemPickupActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AItemPickupActor, ItemData);
	DOREPLIFETIME(AItemPickupActor, bIsContraband);
}

void AItemPickupActor::InitDroppedItem(const FInventoryItemData& InItem, bool bInIsContraband, const FVector& TossVelocity)
{
	if (HasAuthority() && !bInIsContraband && ACaveOddity::IsGoods(InItem))
	{
		// G-89: goods lie about as pieces
		FInventoryItemData One = InItem;
		One.Quantity = 1;
		const int32 Pieces = InItem.Quantity > 8 ? 1 : FMath::Max(1, InItem.Quantity);
		for (int32 i = 0; i < Pieces; ++i)
		{
			ACaveOddity::PopGoods(GetWorld(), Pieces == 1 ? InItem : One, GetActorLocation() + FVector(0.0, 0.0, i * 24.0), TossVelocity);
		}
		Destroy();
		return;
	}
	if (HasAuthority() && ACaveOddity::PopFromBag(GetWorld(), InItem, GetActorLocation(), TossVelocity) > 0)
	{
		Destroy(); // G-174: the duck comes out of the bag as a duck
		return;
	}
	ItemData = InItem;
	ItemData.SlotIndex = -1;
	bIsContraband = bInIsContraband;

	RefreshVisuals();

	if (PickupCollision && PickupCollision->IsSimulatingPhysics())
	{
		PickupCollision->SetPhysicsLinearVelocity(TossVelocity);
	}
}

void AItemPickupActor::OnRep_ItemData()
{
	RefreshVisuals();
}

void AItemPickupActor::RefreshVisuals()
{
	TRACE_CPUPROFILER_EVENT_SCOPE(RY_PickupRefreshVisuals); // F7-08: no disk wait should show inside this
	if (!ItemMesh)
	{
		return;
	}

	const FString IdLower = ItemData.ItemId.ToString().ToLower();
	const FString NameLower = ItemData.DisplayName.ToString().ToLower();

	// Authored 3D drop meshes matching ground pickups (keep native multi-slot PBR materials)
	const TCHAR* AuthoredMeshPath = nullptr;
	FVector AuthoredScale(1.f);
	FVector AuthoredRelLoc(0.f, 0.f, -14.f);

	if (IdLower.Contains(TEXT("fishmeat")) || NameLower.Contains(TEXT("balik eti")))
	{
		AuthoredMeshPath = TEXT("/Game/Art/Fishing/SM_Item_FishMeat.SM_Item_FishMeat");
		AuthoredScale = FVector(1.30f);
		AuthoredRelLoc = FVector(0.f, 0.f, -12.f);
	}
	else if (IdLower.Contains(TEXT("tallow")) || NameLower.Contains(TEXT("ic yagi")))
	{
		AuthoredMeshPath = TEXT("/Game/Art/Fishing/SM_Item_Tallow.SM_Item_Tallow");
		AuthoredScale = FVector(1.35f);
		AuthoredRelLoc = FVector(0.f, 0.f, -16.f);
	}
	else if (IdLower.Contains(TEXT("boot")) || NameLower.Contains(TEXT("cizme")))
	{
		AuthoredMeshPath = TEXT("/Game/Art/Fishing/SM_Catch_YellowBoot.SM_Catch_YellowBoot");
		AuthoredScale = FVector(1.25f);
		AuthoredRelLoc = FVector(0.f, 0.f, -18.f);
	}
	else if (IdLower.Contains(TEXT("necklace")) || NameLower.Contains(TEXT("kolye")))
	{
		AuthoredMeshPath = TEXT("/Game/Art/Fishing/SM_Catch_GoldNecklace.SM_Catch_GoldNecklace");
		AuthoredScale = FVector(1.55f);
		AuthoredRelLoc = FVector(0.f, 0.f, -14.f);
	}
	else if (IdLower.Contains(TEXT("fish")) || NameLower.Contains(TEXT("uskumru")) || NameLower.Contains(TEXT("mercan")) || NameLower.Contains(TEXT("balik")))
	{
		AuthoredMeshPath = NameLower.Contains(TEXT("mercan"))
			? TEXT("/Game/Art/Fishing/SM_Fish_Snapper.SM_Fish_Snapper")
			: TEXT("/Game/Art/Fishing/SM_Fish_Mackerel.SM_Fish_Mackerel");
		AuthoredScale = FVector(1.35f);
		AuthoredRelLoc = FVector(0.f, 0.f, -6.f);
	}

	// G-237: a diamond, a ruby and all else the smugglers know look like on their counter; a box is only for what has no model
	FString GoodsMesh;
	if (const FRYTradeGoodsRow* Goods = AuthoredMeshPath ? nullptr : FRYTrade::FindGoods(ItemData.ItemId); Goods && Goods->Models.Num() > 0)
	{
		GoodsMesh = Goods->Models[0].ToString();
		AuthoredMeshPath = *GoodsMesh;
	}
	const bool bFit = !GoodsMesh.IsEmpty();

	const int32 Generation = ++VisualGeneration;
	if (AuthoredMeshPath)
	{
		// F7-08: no blocking load. Use the mesh if it is already in memory, else stream it and show the shape meanwhile.
		const FSoftObjectPath MeshPath(AuthoredMeshPath);
		auto ApplyAuthored = [this, AuthoredScale, AuthoredRelLoc, bFit](UStaticMesh* Mesh)
		{
			FVector Scale = AuthoredScale, Where = AuthoredRelLoc;
			if (bFit) // as big as a hand, standing where the ball it rolls with touches the ground
			{
				const FBox Box = Mesh->GetBoundingBox();
				Scale = FVector(FMath::Clamp(26.0 / FMath::Max(1.0, Box.GetSize().GetMax()), 0.05, 3.0));
				Where = FVector(-Box.GetCenter().X, -Box.GetCenter().Y, -Box.Min.Z) * Scale - FVector(0.0, 0.0, 23.0);
			}
			ItemMesh->SetStaticMesh(Mesh);
			ItemMesh->EmptyOverrideMaterials();
			ItemMesh->SetRelativeScale3D(Scale);
			ItemMesh->SetRelativeLocation(Where);
		};
		if (UStaticMesh* Loaded = Cast<UStaticMesh>(MeshPath.ResolveObject()))
		{
			ApplyAuthored(Loaded);
			return;
		}
		if (UAssetManager::IsInitialized())
		{
			MeshLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(MeshPath,
				FStreamableDelegate::CreateWeakLambda(this, [this, MeshPath, Generation, ApplyAuthored]()
				{
					if (Generation != VisualGeneration || !ItemMesh)
					{
						return; // The item changed while loading
					}
					if (UStaticMesh* Mesh = Cast<UStaticMesh>(MeshPath.ResolveObject()))
					{
						ApplyAuthored(Mesh);
					}
				}));
		}
	}

	FLinearColor Tint(0.58f, 0.56f, 0.52f, 1.f);
	FVector Scale(0.30f, 0.30f, 0.22f);
	UStaticMesh* ShapeMesh = CubeMesh;

	if (IdLower.Contains(TEXT("wood")) || IdLower.Contains(TEXT("log")))
	{
		ShapeMesh = CylinderMesh;
		Tint = FLinearColor(0.42f, 0.24f, 0.11f, 1.f);
		Scale = FVector(0.18f, 0.18f, 0.44f);
	}
	else if (IdLower.Contains(TEXT("metalsupport")) || IdLower.Contains(TEXT("metal")))
	{
		Tint = FLinearColor(0.32f, 0.36f, 0.40f, 1.f);
		Scale = FVector(0.42f, 0.14f, 0.14f);
	}
	else if (IdLower.Contains(TEXT("ironore")) || IdLower.Contains(TEXT("iron")))
	{
		ShapeMesh = SphereMesh;
		Tint = FLinearColor(0.68f, 0.42f, 0.22f, 1.f);
		Scale = FVector(0.28f, 0.24f, 0.22f);
	}
	else if (IdLower.Contains(TEXT("stone")) || IdLower.Contains(TEXT("rock")) || IdLower.Contains(TEXT("ore")))
	{
		ShapeMesh = SphereMesh;
		Tint = FLinearColor(0.45f, 0.48f, 0.50f, 1.f);
		Scale = FVector(0.28f, 0.24f, 0.22f);
	}
	else if (IdLower.Contains(TEXT("hay")) || IdLower.Contains(TEXT("wheat")) || IdLower.Contains(TEXT("crop")))
	{
		Tint = FLinearColor(0.85f, 0.70f, 0.22f, 1.f);
		Scale = FVector(0.36f, 0.26f, 0.24f);
	}
	else if (IdLower.Contains(TEXT("diamond")))
	{
		Tint = FLinearColor(0.32f, 0.88f, 1.0f, 1.f);
		Scale = FVector(0.20f, 0.20f, 0.20f);
	}
	else if (IdLower.Contains(TEXT("ruby")))
	{
		Tint = FLinearColor(0.88f, 0.16f, 0.22f, 1.f);
		Scale = FVector(0.20f, 0.20f, 0.20f);
	}
	else if (bIsContraband || IdLower.Contains(TEXT("watch")) || IdLower.Contains(TEXT("gold")))
	{
		Tint = FLinearColor(0.92f, 0.74f, 0.18f, 1.f);
		Scale = FVector(0.26f, 0.20f, 0.14f);
	}

	if (ShapeMesh)
	{
		ItemMesh->SetStaticMesh(ShapeMesh);
	}
	ItemMesh->SetRelativeScale3D(Scale);
	ItemMesh->SetRelativeLocation(FVector::ZeroVector);

	if (UMaterialInterface* BaseMat = BasicShapeMaterial.Get())
	{
		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(BaseMat, this);
		if (MID)
		{
			MID->SetVectorParameterValue(TEXT("Color"), Tint);
			ItemMesh->SetMaterial(0, MID);
		}
	}
}

void AItemPickupActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn()))
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
			if (bIsContraband && RYCheckpointWall::IsBetween(Prisoner->GetActorLocation(), GetActorLocation()))
			{
				if (PC) // G-174
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Parmaklıkların arasından geçmiyor.")), ENotifySeverity::Warning);
				}
				return;
			}
			if (bIsContraband)
			{
				// F4-10: Ground contraband pickups (including mined Ruby/Diamond drops) go through the guard/stash choice prompt.
				if (PC)
				{
					PC->OfferContrabandFind(ItemData, this);
				}
				else
				{
					Stash->AddContrabandItem(ItemData);
				}
			}
			else
			{
				Stash->AddLegalItem(ItemData);
				if (PC)
				{
					const FString Label = ItemData.DisplayName.IsEmpty() ? ItemData.ItemId.ToString() : ItemData.DisplayName.ToString();
					PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Yerden alındı: %s x%d"), *Label, FMath::Max(1, ItemData.Quantity))), ENotifySeverity::Success);
				}
			}
			Destroy();
		}
	}
}

FText AItemPickupActor::GetInteractPrompt_Implementation() const
{
	const FString Label = ItemData.DisplayName.IsEmpty() ? ItemData.ItemId.ToString() : ItemData.DisplayName.ToString();
	return FText::FromString(ItemData.Quantity > 1 ? FString::Printf(TEXT("[E] Al: %s (x%d)"), *Label, ItemData.Quantity) : TEXT("[E] Al: ") + Label);
}
