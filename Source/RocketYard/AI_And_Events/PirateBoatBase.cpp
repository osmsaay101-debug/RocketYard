#include "AI_And_Events/PirateBoatBase.h"
#include "AI_And_Events/DockNpc.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Props/DiscoBallActor.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Core/GM_PrisonIsland.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Engine/DataTable.h"
#include "GameFramework/PlayerState.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	struct FBoatSpot
	{
		const TCHAR* BoatId;    // Row in DT_NightBoats
		const TCHAR* Label;
		FVector Location;       // Where the stall stands on a map without pier berths
		float Yaw;              // Crate front toward the middle of the pier
		int32 HomeBerth;        // G-28: the side of the pier the boat likes best
		bool bOnlyHomeBerth;
		float BerthGap;         // G-28: from the pier's centre line to the middle of the hull, cm
	};

	const FBoatSpot BoatSpots[APirateBoatBase::NumBoatSpots] = {
		{ TEXT("Mafia"),    TEXT("Mafya Teknesi"),    FVector(17500.f, -14765.f, 155.f), -90.f, 0, false, 680.f },
		{ TEXT("Dancer"),   TEXT("Dansoz Teknesi"),   FVector(22050.f, -14765.f, 155.f), -90.f, 1, true,  810.f }, // the gangplank is on one side only
		{ TEXT("Stoner"),   TEXT("Esrarkes Teknesi"), FVector(19750.f, -14765.f, 155.f), -90.f, 0, false, 700.f },
		{ TEXT("Drunkard"), TEXT("Alkolik Teknesi"),  FVector(20250.f, -15035.f, 155.f),  90.f, 1, false, 660.f },
	};

	// F5-01: the map's boat models of each trader (static meshes that sail as one)
	TArray<FName> GetBoatMeshes(int32 BoatIndex)
	{
		switch (BoatIndex)
		{
		case 0: return { FName(TEXT("SM_Boat_Rich")) };
		case 1: return { FName(TEXT("SM_Boat_StripClub_Hull")), FName(TEXT("SM_Boat_StripClub_Interior")), FName(TEXT("SM_Boat_StripClub_Gangplank")) };
		case 2: return { FName(TEXT("SM_Boat_Weed")) };
		case 3: return { FName(TEXT("SM_Boat_Antique")) };
		default: return {};
		}
	}

	// The boats list a few headline goods; what prisoners actually find counts as one of those, at a discount
	FName GetPriceAlias(FName ItemId)
	{
		static const TMap<FName, FName> Aliases = {
			{ FName(TEXT("MineRuby")),       FName(TEXT("Diamond")) },
			{ FName(TEXT("VolcanoDiamond")), FName(TEXT("Diamond")) },
			{ FName(TEXT("GoldWatch")),      FName(TEXT("GoldPouch")) },
			{ FName(TEXT("GoldNecklace")),   FName(TEXT("GoldPouch")) },
			{ FName(TEXT("GoldNugget")),     FName(TEXT("GoldPouch")) },
			{ FName(TEXT("GoldenTooth")),    FName(TEXT("GoldPouch")) },
			{ FName(TEXT("Weed_Green")),     FName(TEXT("ContrabandHerb")) },
			{ FName(TEXT("Weed_Purple")),    FName(TEXT("ContrabandHerb")) },
			{ FName(TEXT("Weed_Gold")),      FName(TEXT("ContrabandHerb")) },
		};
		const FName* Alias = Aliases.Find(ItemId);
		return Alias ? *Alias : NAME_None;
	}

	constexpr float AliasPriceRatio = 0.6f;

	bool CanSellToBoat(const FInventoryItemData& Item)
	{
		return Item.Category == EItemCategory::Contraband;
	}
}

APirateBoatBase::APirateBoatBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Voyage = CreateDefaultSubobject<UCOMP_BoatVoyage>(TEXT("Voyage"));

	TradeCrate = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TradeCrate"));
	TradeCrate->SetupAttachment(Root);
	TradeCrate->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CrateFinder(TEXT("/Game/Art/Props/Gameplay/SM_TradeCrate.SM_TradeCrate"));
	if (CrateFinder.Succeeded())
	{
		TradeCrate->SetStaticMesh(CrateFinder.Object);
	}

	CaptainMesh = FDockNpc::Create(this, Root, FVector(0.f, 100.f, 0.f));
	InteractBox = FDockNpc::CreateInteractBox(this, Root, FVector(0.f, 45.f, 85.f), FVector(50.f, 95.f, 90.f));

	SignalLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SignalLight"));
	SignalLight->SetupAttachment(Root);
	SignalLight->SetRelativeLocation(FVector(30.f, 40.f, 190.f));
	SignalLight->SetIntensityUnits(ELightUnits::Lumens);
	SignalLight->SetIntensity(900.f);
	SignalLight->SetAttenuationRadius(520.f);
	SignalLight->SetLightColor(FLinearColor(0.35f, 1.f, 0.45f));
	SignalLight->SetCastShadows(false);

	// F5-11: parts for the boats' night looks
	static ConstructorHelpers::FObjectFinder<UStaticMesh> KitCubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> KitCylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> KitSphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> KitGlowFinder(TEXT("/Game/Art/Ships/Shared/M_BoatGlow.M_BoatGlow"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> KitPaintFinder(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	KitCube = KitCubeFinder.Object;
	KitCylinder = KitCylFinder.Object;
	KitSphere = KitSphereFinder.Object;
	KitGlowMat = KitGlowFinder.Object;
	KitPaintMat = KitPaintFinder.Object;

	static ConstructorHelpers::FObjectFinder<UDataTable> BoatsFinder(TEXT("/Game/Data/DT_NightBoats.DT_NightBoats"));
	if (BoatsFinder.Succeeded())
	{
		NightBoatsTable = BoatsFinder.Object;
	}
}

void APirateBoatBase::BeginPlay()
{
	Super::BeginPlay();
	Voyage->OnVoyageChanged.AddDynamic(this, &APirateBoatBase::HandleVoyageChanged);
	Voyage->OnBerthChanged.AddUObject(this, &APirateBoatBase::UpdateStall);
	OnRep_BoatIndex();
	OnRep_Presence();
}

void APirateBoatBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(APirateBoatBase, bIsPresent);
	DOREPLIFETIME(APirateBoatBase, CurrentPatience);
	DOREPLIFETIME(APirateBoatBase, PlayerPatience);
	DOREPLIFETIME(APirateBoatBase, BoatIndex);
}

void APirateBoatBase::AssignBoat(int32 NewBoatIndex)
{
	if (HasAuthority() && NewBoatIndex >= 0 && NewBoatIndex < NumBoatSpots)
	{
		BoatIndex = NewBoatIndex;
		OnRep_BoatIndex();
	}
}

void APirateBoatBase::OnRep_BoatIndex()
{
	if (BoatIndex >= 0 && BoatIndex < NumBoatSpots)
	{
		const FBoatSpot& Spot = BoatSpots[BoatIndex];
		SetActorLocationAndRotation(Spot.Location, FRotator(0.f, Spot.Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
		Voyage->HomeBerth = Spot.HomeBerth;
		Voyage->bOnlyHomeBerth = Spot.bOnlyHomeBerth;
		Voyage->BerthGap = Spot.BerthGap;
		Voyage->SetBoatActors(GetBoatMeshes(BoatIndex), NAME_None, true);
		Voyage->AddRidersOfClass({ ADiscoBallActor::StaticClass() }); // the strip-club boat's disco ball sails with it
		BuildNightLook();
		Voyage->SyncAttachedVisibility(); // G-02: the new parts take the boat's shown/hidden state
	}
	UpdateStall();
}

void APirateBoatBase::UpdateStall()
{
	FVector At = FVector::ZeroVector;
	FRotator Rot = FRotator::ZeroRotator;
	const bool bBerth = BoatIndex != INDEX_NONE && Voyage->GetStall(At, Rot);
	if (bBerth)
	{
		SetActorLocationAndRotation(At, Rot, false, nullptr, ETeleportType::TeleportPhysics);
	}
	// the two stalls are shared by all the boats, so a trader who is not here tonight leaves nothing behind; without
	// berths or boat models (test maps) the closed stall stays
	const bool bHere = BoatIndex != INDEX_NONE
		&& (bIsPresent || Voyage->GetVoyageState() != EBoatVoyageState::Away || !bBerth || Voyage->GetNumBoatActors() == 0);
	SetActorHiddenInGame(!bHere);
	SetActorEnableCollision(bHere);
}

FVector APirateBoatBase::GetNightLookCenter() const
{
	FVector Sum = FVector::ZeroVector;
	int32 N = 0;
	for (const USceneComponent* C : NightLookParts)
	{
		if (C)
		{
			Sum += C->GetComponentLocation();
			++N;
		}
	}
	return N > 0 ? Sum / N : FVector::ZeroVector;
}

void APirateBoatBase::BuildNightLook()
{
	for (USceneComponent* Old : NightLookParts)
	{
		if (Old)
		{
			Old->DestroyComponent();
		}
	}
	NightLookParts.Reset();

	// G-11: no light at the waterline any more (8000-9000 lm a few cm over the sea lit the water around the pier cyan);
	// the hull glow comes from the emissive strips and bulbs.
	// rich (mafia) = white yacht string lights + radar mast; weed (stoner) = big green glowing flag + green lanterns;
	// antique (drunkard) = mast with a square sail + amber oil lanterns. The strip club has its own neon already.
	if (GetNetMode() == NM_DedicatedServer || (BoatIndex != 0 && BoatIndex != 2 && BoatIndex != 3) || !KitCube || !KitCylinder || !KitSphere || !KitGlowMat || !KitPaintMat)
	{
		return;
	}
	AStaticMeshActor* Lead = Cast<AStaticMeshActor>(Voyage->GetLeadBoatActor());
	UStaticMeshComponent* Hull = Lead ? Lead->GetStaticMeshComponent() : nullptr;
	if (!Hull || !Hull->GetStaticMesh())
	{
		return;
	}

	// the hull's frame: long axis, centre, deck and top heights in world units
	const FBox B = Hull->GetStaticMesh()->GetBoundingBox();
	const FTransform T = Hull->GetComponentTransform();
	const FVector Ext = B.GetExtent();
	const bool bLongX = Ext.X >= Ext.Y;
	const FVector LongLocal = bLongX ? FVector::ForwardVector : FVector::RightVector;
	const FVector Fwd = T.TransformVectorNoScale(LongLocal).GetSafeNormal();
	const FVector Side = FVector::CrossProduct(FVector::UpVector, Fwd).GetSafeNormal();
	const FVector Scale = T.GetScale3D().GetAbs();
	const float HalfLen = (bLongX ? Ext.X * Scale.X : Ext.Y * Scale.Y);
	const float HalfWid = (bLongX ? Ext.Y * Scale.Y : Ext.X * Scale.X);
	const float Height = (B.Max.Z - B.Min.Z) * Scale.Z;
	const FVector Center = T.TransformPosition(FVector(B.GetCenter().X, B.GetCenter().Y, B.Min.Z));
	const FVector Keel = Center;                                   // bottom of the hull (about the waterline)
	const FVector Deck = Center + FVector(0.f, 0.f, Height * 0.42f);
	const FQuat Yaw = FRotationMatrix::MakeFromXZ(Fwd, FVector::UpVector).ToQuat();

	auto Attach = [this, Hull](USceneComponent* C)
	{
		C->SetMobility(EComponentMobility::Movable);
		C->RegisterComponent();
		C->AttachToComponent(Hull, FAttachmentTransformRules::KeepWorldTransform);
		NightLookParts.Add(C);
	};
	auto AddPart = [this, &Attach, &Yaw](UStaticMesh* Mesh, bool bGlow, const FLinearColor& Color, float Glow, const FVector& At, const FVector& SizeCm, const FQuat& Rot)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(!bGlow);
		C->SetWorldLocationAndRotation(At, Yaw * Rot);
		C->SetWorldScale3D(SizeCm / 100.f);
		if (UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(bGlow ? KitGlowMat.Get() : KitPaintMat.Get(), C))
		{
			MID->SetVectorParameterValue(TEXT("Color"), Color);
			if (bGlow)
			{
				MID->SetScalarParameterValue(TEXT("Glow"), Glow);
			}
			C->SetMaterial(0, MID);
		}
		Attach(C);
		return C;
	};
	auto AddLight = [this, &Attach](const FVector& At, const FLinearColor& Color, float Lumens, float Radius)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(this, MakeUniqueObjectName(this, UPointLightComponent::StaticClass(), TEXT("NightLookLight")));
		L->SetIntensityUnits(ELightUnits::Lumens);
		L->SetIntensity(Lumens);
		L->SetAttenuationRadius(Radius);
		L->SetLightColor(Color);
		L->SetCastShadows(false);
		L->SetWorldLocation(At);
		Attach(L);
	};
	// a sagging string of glowing bulbs from A to B
	auto AddString = [this, &AddPart](const FVector& A, const FVector& Bp, int32 Count, float Sag, const FLinearColor& Color, float Size, float Glow)
	{
		for (int32 i = 0; i <= Count; ++i)
		{
			const float U = static_cast<float>(i) / FMath::Max(1, Count);
			FVector P = FMath::Lerp(A, Bp, U);
			P.Z -= Sag * 4.f * U * (1.f - U);
			AddPart(KitSphere, true, Color, Glow, P, FVector(Size), FQuat::Identity);
		}
	};
	const FQuat Upright = FQuat::Identity;

	if (BoatIndex == 0)
	{
		// RICH: a white radar mast on the cabin roof, white masthead light, white bulbs dressing bow-mast-stern, gold strips
		const FLinearColor White(1.f, 0.95f, 0.85f);
		const FLinearColor Gold(1.f, 0.72f, 0.25f);
		const FVector Roof = Center + FVector(0.f, 0.f, Height) - Fwd * HalfLen * 0.1f;
		const FVector MastTop = Roof + FVector(0.f, 0.f, 420.f);
		AddPart(KitCylinder, false, FLinearColor(0.92f, 0.92f, 0.95f), 0.f, Roof + FVector(0.f, 0.f, 210.f), FVector(14.f, 14.f, 420.f), Upright);
		AddPart(KitCube, false, FLinearColor(0.92f, 0.92f, 0.95f), 0.f, MastTop - FVector(0.f, 0.f, 80.f), FVector(16.f, 220.f, 10.f), Upright);
		AddPart(KitSphere, false, FLinearColor(0.95f, 0.95f, 0.98f), 0.f, Roof + FVector(0.f, 0.f, 260.f) + Fwd * 40.f, FVector(70.f, 70.f, 45.f), Upright);
		AddPart(KitSphere, true, White, 6.f, MastTop + FVector(0.f, 0.f, 15.f), FVector(36.f), Upright);
		AddString(Deck + Fwd * HalfLen * 0.95f + FVector(0.f, 0.f, Height * 0.25f), MastTop, 10, 30.f, White, 24.f, 4.f);
		AddString(MastTop, Deck - Fwd * HalfLen * 0.95f + FVector(0.f, 0.f, Height * 0.25f), 10, 30.f, White, 24.f, 4.f);
		for (const float S : { -1.f, 1.f })
		{
			// gold light strips along both sides of the hull, the yacht's long bright line
			AddPart(KitCube, true, Gold, 4.f, Deck + Side * S * HalfWid * 0.98f + FVector(0.f, 0.f, Height * 0.1f), FVector(HalfLen * 1.8f, 5.f, 9.f), Upright);
			AddPart(KitCube, true, Gold, 3.f, Keel + Side * S * HalfWid * 0.9f + FVector(0.f, 0.f, Height * 0.18f), FVector(HalfLen * 1.6f, 5.f, 6.f), Upright);
		}
		AddLight(MastTop, White, 2500.f, 700.f);
	}
	else if (BoatIndex == 2)
	{
		// WEED: a tall pole at the stern with a big glowing green flag, green lanterns at the four corners
		const FLinearColor Green(0.02f, 1.f, 0.06f);
		const FVector PoleBase = Deck - Fwd * HalfLen * 0.7f;
		const float PoleH = 560.f;
		AddPart(KitCylinder, false, FLinearColor(0.45f, 0.36f, 0.18f), 0.f, PoleBase + FVector(0.f, 0.f, PoleH * 0.5f), FVector(12.f, 12.f, PoleH), Upright);
		AddPart(KitCube, true, Green, 0.55f, PoleBase + FVector(0.f, 0.f, PoleH - 80.f) + Fwd * 125.f, FVector(240.f, 6.f, 150.f), Upright);
		AddPart(KitCube, true, FLinearColor(1.f, 0.85f, 0.05f), 0.9f, PoleBase + FVector(0.f, 0.f, PoleH - 80.f) + Fwd * 125.f + Side * 5.f, FVector(90.f, 4.f, 90.f), FQuat(FVector::ForwardVector, PI * 0.25f));
		AddPart(KitCube, true, FLinearColor(1.f, 0.85f, 0.05f), 0.9f, PoleBase + FVector(0.f, 0.f, PoleH - 80.f) + Fwd * 125.f - Side * 5.f, FVector(90.f, 4.f, 90.f), FQuat(FVector::ForwardVector, PI * 0.25f));
		for (const float L : { -0.8f, 0.8f })
		{
			for (const float S : { -1.f, 1.f })
			{
				const FVector Post = Deck + Fwd * HalfLen * L + Side * S * HalfWid * 0.85f;
				AddPart(KitCylinder, false, FLinearColor(0.3f, 0.25f, 0.15f), 0.f, Post + FVector(0.f, 0.f, 60.f), FVector(6.f, 6.f, 120.f), Upright);
				AddPart(KitSphere, true, Green, 1.5f, Post + FVector(0.f, 0.f, 130.f), FVector(44.f), Upright);
			}
		}
		AddLight(PoleBase + FVector(0.f, 0.f, PoleH - 80.f) + Fwd * 125.f, Green, 3000.f, 800.f);
	}
	else
	{
		// ANTIQUE: a tall wooden mast with a yard and a square canvas sail, amber oil lanterns strung bow-mast-stern
		const FLinearColor Amber(1.f, 0.32f, 0.02f);
		const FVector MastBase = Deck + Fwd * HalfLen * 0.05f;
		const float MastH = 680.f;
		const FVector MastTop = MastBase + FVector(0.f, 0.f, MastH);
		AddPart(KitCylinder, false, FLinearColor(0.32f, 0.2f, 0.1f), 0.f, MastBase + FVector(0.f, 0.f, MastH * 0.5f), FVector(20.f, 20.f, MastH), Upright);
		// boom and gaff along the hull, a big canvas sail between them (its shape shows from the side), red stripes
		const FVector SailMid = MastTop - FVector(0.f, 0.f, 300.f) - Fwd * 190.f;
		AddPart(KitCylinder, false, FLinearColor(0.32f, 0.2f, 0.1f), 0.f, MastTop - FVector(0.f, 0.f, 70.f) - Fwd * 190.f, FVector(10.f, 10.f, 400.f), FQuat(FVector::RightVector, PI * 0.5f));
		AddPart(KitCylinder, false, FLinearColor(0.32f, 0.2f, 0.1f), 0.f, MastTop - FVector(0.f, 0.f, 530.f) - Fwd * 190.f, FVector(10.f, 10.f, 400.f), FQuat(FVector::RightVector, PI * 0.5f));
		AddPart(KitCube, true, FLinearColor(0.85f, 0.55f, 0.3f), 0.25f, SailMid, FVector(380.f, 5.f, 450.f), Upright);
		AddPart(KitCube, true, FLinearColor(0.75f, 0.06f, 0.02f), 0.6f, SailMid + FVector(0.f, 0.f, 110.f) + Side * 4.f, FVector(382.f, 4.f, 40.f), Upright);
		AddPart(KitCube, true, FLinearColor(0.75f, 0.06f, 0.02f), 0.6f, SailMid + FVector(0.f, 0.f, 110.f) - Side * 4.f, FVector(382.f, 4.f, 40.f), Upright);
		AddPart(KitCube, true, FLinearColor(0.75f, 0.06f, 0.02f), 0.6f, SailMid - FVector(0.f, 0.f, 110.f) + Side * 4.f, FVector(382.f, 4.f, 40.f), Upright);
		AddPart(KitCube, true, FLinearColor(0.75f, 0.06f, 0.02f), 0.6f, SailMid - FVector(0.f, 0.f, 110.f) - Side * 4.f, FVector(382.f, 4.f, 40.f), Upright);
		AddPart(KitCube, true, FLinearColor(0.8f, 0.05f, 0.02f), 1.0f, MastTop + FVector(0.f, 0.f, 25.f) + Fwd * 60.f, FVector(120.f, 3.f, 30.f), Upright);
		AddString(Deck + Fwd * HalfLen * 0.95f + FVector(0.f, 0.f, Height * 0.2f), MastTop - FVector(0.f, 0.f, 40.f), 6, 60.f, Amber, 36.f, 1.8f);
		AddString(MastTop - FVector(0.f, 0.f, 40.f), Deck - Fwd * HalfLen * 0.95f + FVector(0.f, 0.f, Height * 0.2f), 6, 60.f, Amber, 36.f, 1.8f);
		AddLight(SailMid + Side * 220.f, FLinearColor(1.f, 0.55f, 0.2f), 4500.f, 700.f);
		AddLight(SailMid - Side * 220.f, FLinearColor(1.f, 0.55f, 0.2f), 4500.f, 700.f);
	}
}

FName APirateBoatBase::GetBoatId() const
{
	return (BoatIndex >= 0 && BoatIndex < NumBoatSpots) ? FName(BoatSpots[BoatIndex].BoatId) : NAME_None;
}

void APirateBoatBase::SetPresentTonight(bool bPresent)
{
	if (!HasAuthority())
	{
		return;
	}
	bWantedTonight = bPresent;
	if (Voyage->GetNumBoatActors() == 0)
	{
		// No boat model on this map: the trader just opens and closes
		HandleVoyageChanged(bPresent ? EBoatVoyageState::Docked : EBoatVoyageState::Away);
		return;
	}
	if (bPresent)
	{
		Voyage->StartArrive(); // trade opens when it has moored (HandleVoyageChanged)
	}
	else
	{
		bIsPresent = false;
		OnRep_Presence();
		Voyage->StartLeave();
	}
}

void APirateBoatBase::HandleVoyageChanged(EBoatVoyageState NewState)
{
	UpdateStall();
	if (!HasAuthority())
	{
		return;
	}
	const bool bOpen = NewState == EBoatVoyageState::Docked && bWantedTonight;
	if (bOpen && !bIsPresent)
	{
		CurrentPatience = MaxPatience;
		PlayerPatience.Reset(); // F5-03: every prisoner starts the night with full patience
	}
	bIsPresent = bOpen;
	OnRep_Presence();
}

void APirateBoatBase::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// F5-01: the boat casts off before dawn, so it is gone when the day starts
	if (HasAuthority() && bIsPresent && Voyage->GetNumBoatActors() > 0)
	{
		const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
		if (IslandState && IslandState->CurrentPhase == EDayPhase::Night
			&& IslandState->GetPhaseTimeRemaining() <= Voyage->LeaveSeconds + LeaveBeforeDawnSeconds)
		{
			SetPresentTonight(false);
		}
	}
}

void APirateBoatBase::OnRep_Presence()
{
	UpdateStall();
	CaptainMesh->SetVisibility(bIsPresent);
	SignalLight->SetVisibility(bIsPresent);
	if (bIsPresent)
	{
		FDockNpc::PlayIdle(CaptainMesh);
	}
}

FText APirateBoatBase::GetBoatDisplayName() const
{
	const FName Id = GetBoatId();
	if (NightBoatsTable && !Id.IsNone())
	{
		TArray<FNightBoatRow*> Rows;
		NightBoatsTable->GetAllRows<FNightBoatRow>(TEXT("GetBoatDisplayName"), Rows);
		for (const FNightBoatRow* Row : Rows)
		{
			if (Row && Row->BoatId == Id && !Row->BoatDisplayName.IsEmpty())
			{
				return Row->BoatDisplayName;
			}
		}
	}
	return (BoatIndex >= 0 && BoatIndex < NumBoatSpots) ? FText::FromString(BoatSpots[BoatIndex].Label) : FText::GetEmpty();
}

int32 APirateBoatBase::GetBuyPriceForItem(FName BoatId, const FInventoryItemData& Item) const
{
	// F6-02: while the quota reward is cut the night boats pay less (the multiplier is replicated, the UI agrees)
	const AGS_IslandState* PayState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	const float PayMultiplier = PayState ? FMath::Clamp(PayState->NightBoatPayMultiplier, 0.f, 1.f) : 1.f;
	const int32 Price = GetTablePriceForItem(BoatId, Item);
	return PayMultiplier < 1.f ? FMath::Max(1, FMath::RoundToInt(Price * PayMultiplier)) : Price;
}

int32 APirateBoatBase::GetTablePriceForItem(FName BoatId, const FInventoryItemData& Item) const
{
	const FName Alias = GetPriceAlias(Item.ItemId);
	if (NightBoatsTable)
	{
		TArray<FNightBoatRow*> Rows;
		NightBoatsTable->GetAllRows<FNightBoatRow>(TEXT("GetBuyPriceForItem"), Rows);
		for (const FNightBoatRow* Row : Rows)
		{
			if (!Row || Row->BoatId != BoatId)
			{
				continue;
			}
			if (const int32* ExactPrice = Row->ItemBuyPrices.Find(Item.ItemId))
			{
				return *ExactPrice;
			}
			if (const int32* AliasPrice = Alias.IsNone() ? nullptr : Row->ItemBuyPrices.Find(Alias))
			{
				return FMath::Max(Item.BaseValue, FMath::RoundToInt(*AliasPrice * AliasPriceRatio));
			}
		}
	}

	return Item.BaseValue;
}

int32 APirateBoatBase::CalculateTotalStashOffer(ACH_Prisoner* Prisoner) const
{
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return 0;
	}

	int32 TotalOffer = 0;
	for (const FInventoryItemData& Item : Prisoner->GetStashComponent()->SecretStash)
	{
		if (CanSellToBoat(Item))
		{
			TotalOffer += GetBuyPriceForItem(GetBoatId(), Item) * FMath::Max(1, Item.Quantity);
		}
	}
	return TotalOffer;
}

void APirateBoatBase::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!PC)
	{
		return;
	}

	if (!bIsPresent && Voyage->GetVoyageState() == EBoatVoyageState::Arriving)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tekne iskeleye yanasiyor. Demirleyince ticaret acilir.")), ENotifySeverity::Info);
		return;
	}
	if (!bIsPresent && Voyage->GetVoyageState() == EBoatVoyageState::Leaving)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tekne halati cozdu, bu gecelik ticaret bitti.")), ENotifySeverity::Warning);
		return;
	}
	if (!bIsPresent)
	{
		const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
		const bool bNight = IslandState && IslandState->CurrentPhase == EDayPhase::Night;
		PC->Client_ShowStatusMessage(FText::FromString(bNight
			? FString::Printf(TEXT("Bu tekne bu gece mal almiyor. Bu gece alan: %s (yesil isikli kasa)"), *IslandState->ActiveNightBoatName.ToString())
			: FString(TEXT("Teknede kimse yok. Kaptanlar gece olunca iskeleye cikar."))), ENotifySeverity::Warning);
		return;
	}

	if (GetPatienceFor(PC->PlayerState) <= 0.f)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kaptan seninle pazarliktan bikti, bu gece senden mal almiyor!")), ENotifySeverity::Warning);
		return;
	}

	PC->Client_OpenPirateHaggleUI(this, CalculateTotalStashOffer(Cast<ACH_Prisoner>(PC->GetPawn())));
}

FText APirateBoatBase::GetInteractPrompt_Implementation() const
{
	const FString Label = (BoatIndex >= 0 && BoatIndex < NumBoatSpots) ? BoatSpots[BoatIndex].Label : TEXT("Gece Teknesi");
	return FText::FromString(bIsPresent
		? FString::Printf(TEXT("[E] %s ile Pazarlik Yap"), *Label)
		: FString::Printf(TEXT("[E] %s (Kapali)"), *Label));
}

bool APirateBoatBase::CanSellItemToBoat(const FInventoryItemData& Item)
{
	return CanSellToBoat(Item);
}

float APirateBoatBase::GetPatienceFor(const APlayerState* PlayerState) const
{
	const int32 Id = PlayerState ? PlayerState->GetPlayerId() : INDEX_NONE;
	for (const FBoatPatienceEntry& Entry : PlayerPatience)
	{
		if (Entry.PlayerId == Id)
		{
			return Entry.Patience;
		}
	}
	return MaxPatience;
}

float& APirateBoatBase::PatienceRef(const APlayerState* PlayerState)
{
	const int32 Id = PlayerState ? PlayerState->GetPlayerId() : INDEX_NONE;
	for (FBoatPatienceEntry& Entry : PlayerPatience)
	{
		if (Entry.PlayerId == Id)
		{
			return Entry.Patience;
		}
	}
	FBoatPatienceEntry& Added = PlayerPatience.AddDefaulted_GetRef();
	Added.PlayerId = Id;
	Added.Patience = MaxPatience;
	return Added.Patience;
}

bool APirateBoatBase::SellItemsToBoat(APC_PrisonerController* Seller, const TArray<FBoatSaleLine>& Lines, bool bSendToSharedVault, float RequestedMarkupPercent, int32& OutFinalPrice)
{
	OutFinalPrice = 0;
	ACH_Prisoner* Prisoner = Seller ? Cast<ACH_Prisoner>(Seller->GetPawn()) : nullptr;
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!HasAuthority() || !bIsPresent || !Stash || !Seller->PlayerState || Lines.Num() == 0 || Lines.Num() > 64
		|| GetPatienceFor(Seller->PlayerState) <= 0.f)
	{
		return false;
	}

	// Merge the lines, then check each against what the stash really holds
	TMap<FName, int32> Wanted;
	for (const FBoatSaleLine& Line : Lines)
	{
		if (Line.ItemId.IsNone() || Line.Quantity <= 0)
		{
			return false;
		}
		Wanted.FindOrAdd(Line.ItemId) += Line.Quantity;
	}

	int32 BaseOffer = 0;
	for (const TPair<FName, int32>& Want : Wanted)
	{
		const FInventoryItemData* Sample = Stash->SecretStash.FindByPredicate([&Want](const FInventoryItemData& Item) { return Item.ItemId == Want.Key; });
		if (!Sample || !CanSellToBoat(*Sample) || Stash->CountItem(true, Want.Key) < Want.Value)
		{
			return false;
		}
		BaseOffer += GetBuyPriceForItem(GetBoatId(), *Sample) * Want.Value;
	}

	float& Patience = PatienceRef(Seller->PlayerState);
	const bool bAccepted = EvaluateHaggleOffer(Seller, BaseOffer, RequestedMarkupPercent, Patience, OutFinalPrice);
	ForceNetUpdate();
	if (!bAccepted)
	{
		return false;
	}

	for (const TPair<FName, int32>& Want : Wanted)
	{
		Stash->TakeItem(true, Want.Key, Want.Value);
	}

	if (bSendToSharedVault)
	{
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->ContributeToSharedVault(OutFinalPrice);
		}
	}
	else
	{
		Stash->AddPersonalCoins(OutFinalPrice);
	}
	return true;
}

bool APirateBoatBase::SellStashToBoat(APC_PrisonerController* Seller, bool bSendToSharedVault, float RequestedMarkupPercent, int32& OutFinalPrice)
{
	OutFinalPrice = 0;
	ACH_Prisoner* Prisoner = Seller ? Cast<ACH_Prisoner>(Seller->GetPawn()) : nullptr;
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!Stash)
	{
		return false;
	}

	// Everything the boat buys, as one sale
	TArray<FBoatSaleLine> Lines;
	for (const FInventoryItemData& Item : Stash->SecretStash)
	{
		if (CanSellToBoat(Item))
		{
			FBoatSaleLine& Line = Lines.AddDefaulted_GetRef();
			Line.ItemId = Item.ItemId;
			Line.Quantity = FMath::Max(1, Item.Quantity);
		}
	}
	return SellItemsToBoat(Seller, Lines, bSendToSharedVault, RequestedMarkupPercent, OutFinalPrice);
}

bool APirateBoatBase::EvaluateHaggleOffer(APC_PrisonerController* Seller, int32 BaseOffer, float RequestedMarkupPercent, float& InOutPatience, int32& OutFinalPrice)
{
	OutFinalPrice = 0;
	if (!HasAuthority() || !Seller || BaseOffer <= 0)
	{
		return false;
	}

	// A greedy offer costs patience; the captain may walk away from the deal, more likely the more annoyed he is
	const float Markup = FMath::Clamp(RequestedMarkupPercent, 0.f, 25.f);
	const float RefusalChance = Markup <= 0.f ? 0.f : (Markup / 100.f) * (2.f - InOutPatience / FMath::Max(1.f, MaxPatience));
	const bool bRefused = FMath::FRand() < RefusalChance;
	InOutPatience = FMath::Max(0.f, InOutPatience - Markup * (bRefused ? 2.f : 1.f));
	if (bRefused)
	{
		return false;
	}

	OutFinalPrice = FMath::RoundToInt(BaseOffer * (1.f + Markup / 100.f));
	return true;
}
