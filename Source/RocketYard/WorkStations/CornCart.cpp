#include "WorkStations/CornCart.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYMatchStats.h"
#include "Core/RYUseKeys.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "Player/RYHandRig.h"
#include "Player/RYSmokeField.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/CornPull.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/OddityLocal.h"
#include "WorkStations/Tuktuk.h"

namespace CartLocal
{
	// On the model (Tools/Blender/build_corn_cart_g362.py): +X = the mouth, the origin on the ground between the wheels
	const FVector PipePivot(-10.0, 0.0, 110.0);
	/** The end of the pipe from its foot */
	const FVector PipeEnd(62.0, 0.0, 38.0);
	const FVector RollerBack(37.5, 10.5, 54.5), RollerFront(95.5, 13.5, 28.5);
	const FVector WheelAt(0.0, 44.5, 30.0);
	constexpr double WheelRadius = 29.5;
	const FVector Grips(-104.0, 30.0, 94.0);
	const FVector Exhaust(-61.5, 22.5, 104.0);
	constexpr double MouthOut = 95.0;
	/** What of it bumps against things: above the slope of the ground */
	const FVector BumpMiddle(4.0, 0.0, 72.0), BumpHalf(98.0, 42.0, 22.0);
	constexpr float HeadingSteps = 90.f;
	constexpr float HatSeconds = 25.f;
	constexpr int32 MostHeap = 26;
	const FLinearColor HuskColor(0.55f, 0.50f, 0.20f);

	FInventoryItemData Goods(const TCHAR* Id, const TCHAR* Name, int32 Count)
	{
		FInventoryItemData Item;
		Item.ItemId = FName(Id);
		Item.DisplayName = FText::FromString(Name);
		Item.Category = EItemCategory::LegalQuota;
		Item.Quantity = Count;
		Item.QuotaValue = 1;
		return Item;
	}
	FInventoryItemData Corn(int32 Count) { return Goods(TEXT("Hay"), TEXT("Mısır"), Count); }

	ACH_Prisoner* PawnOf(const APC_PrisonerController* PC) { return PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr; }

	FRotator Aim(const ACH_Prisoner* Who) { return Who->GetController() ? Who->GetControlRotation() : Who->GetBaseAimRotation(); }

	double Feet(const ACharacter& Who) { return Who.GetActorLocation().Z - Who.GetCapsuleComponent()->GetScaledCapsuleHalfHeight(); }

	ACH_Prisoner* HolderOf(const ACaveOddity* Basket) { return Cast<ACH_Prisoner>(Basket->GetAttachParentActor()); }

	/** The corn basket a cob between these two points falls into */
	ACaveOddity* BasketAt(const UWorld* World, const FVector& From, const FVector& To)
	{
		const FRYCornCartRules& Rules = FRYCornCartRules::Get();
		const FInventoryItemData One = Corn(1);
		for (const TWeakObjectPtr<ACaveOddity>& Weak : OddLocal::All)
		{
			ACaveOddity* O = Weak.Get();
			if (IsValid(O) && O->GetWorld() == World && O->IsBasket() && O->TakesIn(One) && O->GetBasketRoom() > 0
				&& FMath::PointDistToSegment(O->GetActorLocation(), From, To) < (HolderOf(O) ? Rules.CatchHeld : Rules.CatchStanding))
			{
				return O;
			}
		}
		return nullptr;
	}

	/** The tuktuk whose bed it falls onto */
	ATuktuk* BedAt(UWorld* World, const FVector& To, const FVector& Speed)
	{
		for (TActorIterator<ATuktuk> It(World); It && Speed.Z < 0.0; ++It)
		{
			const FBoxSphereBounds& Bed = It->GetBed()->Bounds;
			if (It->IsInside(To) && To.Z < Bed.Origin.Z + Bed.BoxExtent.Z + 25.0 && To.Z > Bed.Origin.Z - Bed.BoxExtent.Z)
			{
				return *It;
			}
		}
		return nullptr;
	}

	bool HitsGround(const AActor* Cart, const FVector& From, const FVector& To, FHitResult& Out)
	{
		return Cart->GetWorld()->LineTraceSingleByObjectType(Out, From, To, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(SCENE_QUERY_STAT(CornShot), false, Cart));
	}
}

using namespace CartLocal;

// =====================================================================================================================
// What it is made of
// =====================================================================================================================

ACornCart::ACornCart()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics; // after the one who pushes it has walked
	bReplicates = true;
	bAlwaysRelevant = true; // the stripped rows are seen from everywhere
	SetNetUpdateFrequency(30.f);

	Foot = CreateDefaultSubobject<USceneComponent>(TEXT("Foot"));
	SetRootComponent(Foot);
	Shaker = CreateDefaultSubobject<USceneComponent>(TEXT("Shaker"));
	Shaker->SetupAttachment(Foot);
	auto Part = [this](const TCHAR* Name, USceneComponent* On, UStaticMesh* Mesh)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(On);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		return C;
	};
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BodyFinder(TEXT("/Game/Art/Props/CornCart/SM_CornCart.SM_CornCart"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> RollerFinder(TEXT("/Game/Art/Props/CornCart/SM_CornCart_Roller.SM_CornCart_Roller"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> WheelFinder(TEXT("/Game/Art/Props/CornCart/SM_CornCart_Wheel.SM_CornCart_Wheel"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PipeFinder(TEXT("/Game/Art/Props/CornCart/SM_CornCart_Pipe.SM_CornCart_Pipe"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> HuskFinder(TEXT("/Game/Art/Props/CornCart/SM_CornCart_Husk.SM_CornCart_Husk"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CobFinder(TEXT("/Game/Art/Props/Goods/SM_Goods_Corn.SM_Goods_Corn"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> StoneFinder(TEXT("/Game/Art/DailyCave/SM_BreakRock_S1.SM_BreakRock_S1"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MoleFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Body.SM_FarmMole_Body"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> HeadFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Head.SM_FarmMole_Head"));
	CobMesh = CobFinder.Object;
	StoneMesh = StoneFinder.Object;

	CartBody = Part(TEXT("CartBody"), Shaker, BodyFinder.Object);
	CartBody->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	RollerLeft = Part(TEXT("RollerLeft"), Shaker, RollerFinder.Object);
	RollerRight = Part(TEXT("RollerRight"), Shaker, RollerFinder.Object);
	CartPipe = Part(TEXT("CartPipe"), Shaker, PipeFinder.Object);
	CartPipe->SetRelativeLocation(PipePivot);
	WheelLeft = Part(TEXT("WheelLeft"), Foot, WheelFinder.Object);
	WheelLeft->SetRelativeLocation(WheelAt * FVector(1.0, -1.0, 1.0));
	WheelRight = Part(TEXT("WheelRight"), Foot, WheelFinder.Object);
	WheelRight->SetRelativeLocation(WheelAt);

	auto Many = [this](const TCHAR* Name, USceneComponent* On, UStaticMesh* Mesh)
	{
		UInstancedStaticMeshComponent* C = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		C->SetupAttachment(On);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(false);
		return C;
	};
	Heap = Many(TEXT("Heap"), Shaker, CobFinder.Object);
	Husks = Many(TEXT("Husks"), Foot, HuskFinder.Object);
	Husks->SetUsingAbsoluteLocation(true);
	Husks->SetUsingAbsoluteRotation(true);
	Husks->SetUsingAbsoluteScale(true);

	MoleLook = Part(TEXT("MoleLook"), Foot, MoleFinder.Object);
	MoleLook->SetUsingAbsoluteLocation(true);
	MoleLook->SetUsingAbsoluteRotation(true);
	MoleLook->SetUsingAbsoluteScale(true);
	MoleLook->SetVisibility(false);
	MoleLookHead = Part(TEXT("MoleLookHead"), MoleLook, HeadFinder.Object);
	MoleLookHead->SetRelativeLocation(FVector(4.0, 0.0, 36.0));
	MoleLookHead->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<USoundAttenuation> NearFinder(TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits"));
	static ConstructorHelpers::FObjectFinder<USoundBase> MotorFinder(TEXT("/Game/Audio/Environment/SFX_Tuktuk_Engine_Loop.SFX_Tuktuk_Engine_Loop"));
	MotorSound = CreateDefaultSubobject<UAudioComponent>(TEXT("MotorSound"));
	MotorSound->SetupAttachment(Foot);
	MotorSound->SetSound(MotorFinder.Object);
	MotorSound->AttenuationSettings = NearFinder.Object;
	MotorSound->bAutoActivate = false;
}

void ACornCart::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACornCart, Pusher);
	DOREPLIFETIME(ACornCart, Where);
	DOREPLIFETIME(ACornCart, Heading);
	DOREPLIFETIME(ACornCart, PipeWay);
	DOREPLIFETIME(ACornCart, Mode);
	DOREPLIFETIME(ACornCart, Cobs);
	DOREPLIFETIME(ACornCart, Strain);
	DOREPLIFETIME(ACornCart, Stripped);
}

ACornCart* ACornCart::Make(ADenseCornfieldManager* Field)
{
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	const FVector Off = Field ? Rules.Park - Field->GetActorLocation() : FVector::ZeroVector;
	if (!Field || Rules.Park.IsZero() || FMath::Abs(Off.X) > Field->HalfExtentX + Rules.BeyondField || FMath::Abs(Off.Y) > Field->HalfExtentY + Rules.BeyondField)
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return Field->GetWorld()->SpawnActor<ACornCart>(StaticClass(), Rules.Park, FRotator(0.f, Rules.ParkYaw, 0.f), Params);
}

ACornCart* ACornCart::Find(const UWorld* World)
{
	for (TActorIterator<ACornCart> It(World); World && It; ++It)
	{
		return *It;
	}
	return nullptr;
}

float ACornCart::SpeedCap(const ACH_Prisoner* Prisoner)
{
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	const ACornCart* Cart = Tactile ? Cast<ACornCart>(Tactile->GetActiveStation()) : nullptr;
	if (!Cart)
	{
		return UE_BIG_NUMBER;
	}
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	return Cart->Mode == ERYCornCartMode::Jammed ? 1.f : Rules.MostSpeed * (1.f - 0.2f * FMath::Clamp(static_cast<float>(Cart->Cobs) / FMath::Max(1, Rules.Full), 0.f, 1.f));
}

void ACornCart::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		Stripped.SetNumZeroed(FMath::DivideAndRoundUp(Columns() * Rows(), 8));
		Stand(GetActorLocation(), GetActorRotation().Yaw);
	}
	else if (!Where.IsZero())
	{
		OnRep_Where();
	}
	SeenPipe = PipeWay;
	OnRep_Pusher();
}

void ACornCart::EndPlay(const EEndPlayReason::Type Reason)
{
	if (HasAuthority() && Reason == EEndPlayReason::Destroyed)
	{
		LetGo(ERYTactileEndReason::Interrupted);
	}
	HoldBody(nullptr);
	for (const FHat& Hat : Hats)
	{
		if (Hat.Worn.IsValid())
		{
			Hat.Worn->SetVisibility(true);
		}
	}
	Hats.Reset();
	Super::EndPlay(Reason);
}

FVector ACornCart::GetMouth() const { return SeenAt + FRotator(0.f, SeenYaw, 0.f).Vector() * MouthOut; }

FTransform ACornCart::PipeFoot() const
{
	return FTransform(FRotator(0.f, HasAuthority() ? static_cast<float>(PipeWay) : SeenPipe, 0.f), PipePivot) * GetActorTransform();
}

// =====================================================================================================================
// The squares of the field
// =====================================================================================================================

ADenseCornfieldManager* ACornCart::Field() const
{
	if (!FieldKept.IsValid())
	{
		FieldKept = ADenseCornfieldManager::Find(GetWorld());
	}
	return FieldKept.Get();
}

int32 ACornCart::Columns() const { return Field() ? FMath::CeilToInt(Field()->HalfExtentX * 2.f / FMath::Max(60.f, FRYCornCartRules::Get().Square)) : 0; }
int32 ACornCart::Rows() const { return Field() ? FMath::CeilToInt(Field()->HalfExtentY * 2.f / FMath::Max(60.f, FRYCornCartRules::Get().Square)) : 0; }

int32 ACornCart::SquareAt(const FVector& At) const
{
	const ADenseCornfieldManager* Corn = Field();
	if (!Corn || !Corn->IsInsideField(At.X, At.Y) || Corn->IsInsideAvoidZone(At.X, At.Y))
	{
		return INDEX_NONE;
	}
	const float Square = FMath::Max(60.f, FRYCornCartRules::Get().Square);
	const FVector On = At - Corn->GetActorLocation() + FVector(Corn->HalfExtentX, Corn->HalfExtentY, 0.0);
	const int32 X = FMath::FloorToInt(On.X / Square), Y = FMath::FloorToInt(On.Y / Square);
	return X >= 0 && Y >= 0 && X < Columns() && Y < Rows() ? Y * Columns() + X : INDEX_NONE;
}

int32 ACornCart::Debug_CountStripped() const
{
	int32 Count = 0;
	for (const uint8 Bits : Stripped)
	{
		Count += FMath::CountBits(Bits);
	}
	return Count;
}

int32 ACornCart::Debug_CountShown() const
{
	int32 Count = 0;
	for (const uint8 Bits : ShownStripped)
	{
		Count += FMath::CountBits(Bits);
	}
	return Count;
}

void ACornCart::ShowStripped()
{
	ADenseCornfieldManager* Corn = Field();
	UInstancedStaticMeshComponent* Plants = Corn ? Corn->DenseCornISM.Get() : nullptr;
	if (ShownStripped == Stripped || !Plants || Plants->GetInstanceCount() == 0)
	{
		return;
	}
	if (CornIn.Num() == 0)
	{
		for (int32 i = 0; i < Plants->GetInstanceCount(); ++i)
		{
			FTransform At;
			if (Plants->GetInstanceTransform(i, At, true))
			{
				if (const int32 Index = SquareAt(At.GetLocation()); Index != INDEX_NONE)
				{
					CornIn.FindOrAdd(Index).Add(i);
				}
			}
		}
	}
	auto Bit = [](const TArray<uint8>& Bits, int32 Index) { return Bits.IsValidIndex(Index / 8) && (Bits[Index / 8] >> (Index % 8) & 1) != 0; };
	const TArray<uint8> Before = ShownStripped;
	ShownStripped = Stripped;
	bool bBack = false;
	auto LayHusks = [this, Corn](int32 Index)
	{
		FRandomStream Rng(Index * 7919 + 17);
		const float Square = FRYCornCartRules::Get().Square;
		const FVector Corner = Corn->GetActorLocation() - FVector(Corn->HalfExtentX, Corn->HalfExtentY, 0.0) + FVector(Index % Columns(), Index / Columns(), 0.0) * Square;
		for (int32 i = 0; i < 2; ++i)
		{
			const FVector At = Corner + FVector(Rng.FRandRange(0.15f, 0.85f), Rng.FRandRange(0.15f, 0.85f), 0.0) * Square;
			float Z = 0.f;
			if (Corn->IsInsideField(At.X, At.Y) && Corn->SampleGroundZ(At.X, At.Y, Z))
			{
				Husks->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), FVector(At.X, At.Y, Z), FVector(Rng.FRandRange(0.8f, 1.15f))), true);
			}
		}
	};
	for (int32 Index = 0; Index < Stripped.Num() * 8; ++Index)
	{
		const bool bNow = Bit(Stripped, Index), bWas = Bit(Before, Index);
		if (bNow == bWas)
		{
			continue;
		}
		bBack |= bWas;
		if (bNow)
		{
			LayHusks(Index);
		}
		if (const TArray<int32>* Here = CornIn.Find(Index))
		{
			for (const int32 i : *Here)
			{
				if (bNow)
				{
					// Pulled about, but it stands: a little lower and out of line
					FTransform At;
					Plants->GetInstanceTransform(i, At, true);
					CornWas.Add(i, At);
					FRandomStream Rng(i * 31 + 5);
					const FVector Axis = FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f).Vector();
					const FQuat Leans(Axis, FMath::DegreesToRadians(Rng.FRandRange(7.f, 15.f)));
					Plants->UpdateInstanceTransform(i, FTransform(Leans * At.GetRotation(), At.GetLocation(), At.GetScale3D() * FVector(0.92, 0.92, 0.93)), true, false, true);
				}
				else if (const FTransform* Was = CornWas.Find(i))
				{
					Plants->UpdateInstanceTransform(i, *Was, true, false, true);
				}
			}
		}
	}
	Plants->MarkRenderStateDirty();
	if (bBack)
	{
		Husks->ClearInstances();
		for (int32 Index = 0; Index < Stripped.Num() * 8; ++Index)
		{
			if (Bit(Stripped, Index))
			{
				LayHusks(Index);
			}
		}
	}
}

// =====================================================================================================================
// Where it is
// =====================================================================================================================

bool ACornCart::GroundAt(const FVector& At, double& OutZ) const
{
	FHitResult Hit;
	if (HitsGround(this, At + FVector(0.0, 0.0, 130.0), At - FVector(0.0, 0.0, 260.0), Hit) && Hit.ImpactNormal.Z > 0.5)
	{
		OutZ = Hit.ImpactPoint.Z;
		return true;
	}
	return false;
}

FTransform ACornCart::StandingAt(const FVector& At, float Yaw) const
{
	const FVector Fwd = FRotator(0.f, Yaw, 0.f).Vector();
	double Front = At.Z, Back = At.Z, Middle = At.Z;
	const bool bBoth = GroundAt(At + Fwd * 60.0, Front) && GroundAt(At - Fwd * 60.0, Back);
	GroundAt(At, Middle);
	const float Pitch = bBoth ? FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Front - Back, 120.0)), -22.0, 22.0) : 0.f;
	return FTransform(FRotator(Pitch, Yaw, 0.f), FVector(At.X, At.Y, bBoth ? (Front + Back) * 0.5 : Middle));
}

void ACornCart::Stand(const FVector& At, float Yaw)
{
	const FTransform Now = StandingAt(At, Yaw);
	SeenAt = Now.GetLocation();
	SeenYaw = FRotator::NormalizeAxis(Yaw);
	SetActorTransform(Now);
	if (HasAuthority())
	{
		Where = SeenAt;
		Heading = static_cast<int16>(FMath::RoundToInt(SeenYaw * HeadingSteps));
	}
	bPlaced = true;
}

bool ACornCart::Fits(const FVector& At, float Yaw) const
{
	const FTransform Here = StandingAt(At, Yaw);
	return !GetWorld()->OverlapAnyTestByObjectType(Here.TransformPosition(BumpMiddle), Here.GetRotation(), FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeBox(BumpHalf),
		FCollisionQueryParams(SCENE_QUERY_STAT(CornCart), false, this));
}

bool ACornCart::MayStand(const FVector& At) const
{
	const ADenseCornfieldManager* Corn = Field();
	bool bNear = Corn && Corn->IsInsideField(At.X, At.Y);
	for (int32 i = 0; Corn && i < 8 && !bNear; ++i)
	{
		const FVector Beside = At + FRotator(0.f, 45.f * i, 0.f).Vector() * FRYCornCartRules::Get().BeyondField;
		bNear = Corn->IsInsideField(Beside.X, Beside.Y);
	}
	return bNear;
}

bool ACornCart::Follow(ACH_Prisoner& Who, float DeltaSeconds)
{
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	const FVector Him(Who.GetActorLocation().X, Who.GetActorLocation().Y, Feet(Who));
	auto Before = [&](float Yaw) { return Him + FRotator(0.f, Yaw, 0.f).Vector() * Rules.Ahead; };
	const float Turned_ = Mode == ERYCornCartMode::Jammed ? SeenYaw : CornCartRules::Heading(SeenYaw, Who.GetVelocity(), Rules.TurnRate, DeltaSeconds);
	const bool bStuck = !Fits(SeenAt, SeenYaw); // never held fast by what it stands in already
	for (const float Yaw : { Turned_, SeenYaw })
	{
		const FVector To = FMath::VInterpConstantTo(SeenAt, Before(Yaw), DeltaSeconds, 900.f);
		if ((bStuck || Fits(To, Yaw)) && MayStand(To))
		{
			Stand(To, Yaw);
			Who.SetActorRotation(FRotator(0.f, SeenYaw, 0.f));
			return true;
		}
	}
	Who.SetActorRotation(FRotator(0.f, SeenYaw, 0.f));
	return FVector::Dist2D(Before(SeenYaw), SeenAt) < Rules.SlipsAt;
}

float ACornCart::PipeFor(const ACH_Prisoner& Who) const
{
	const float Side = FRYCornCartRules::Get().PipeSide;
	return FMath::Clamp(FMath::FindDeltaAngleDegrees(SeenYaw, static_cast<float>(Aim(&Who).Yaw)), -Side, Side);
}

void ACornCart::OnRep_Where()
{
	if (!bPlaced || FVector::Dist(Where, SeenAt) > 500.0) // it came, or it was put back over night
	{
		Stand(Where, Heading / HeadingSteps);
	}
}

void ACornCart::OnRep_Pusher()
{
	// Pushed, it goes through people (they are shoved aside); standing it is in their way
	CartBody->SetCollisionResponseToChannel(ECC_Pawn, Pusher ? ECR_Ignore : ECR_Block);
	HoldBody(Pusher);
}

void ACornCart::HoldBody(ACH_Prisoner* Who)
{
	// W pushes along the cart, A and D turn it, the mouse only aims: so he can throw aside while he pushes straight on
	if (BodyHeld.Get() != Who)
	{
		if (BodyHeld.IsValid())
		{
			BodyHeld->bUseControllerRotationYaw = true;
		}
		BodyHeld = Who;
		if (Who)
		{
			Who->bUseControllerRotationYaw = false;
		}
	}
}

// =====================================================================================================================
// Server: the hands on it
// =====================================================================================================================

void ACornCart::Interact_Implementation(AController* Interactor)
{
	// Who: a prisoner with free hands, and nobody else has it. How far: measured here. How often: once per third of a second
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Who || Pusher || Now < NextGrab || Mode == ERYCornCartMode::Burst || !OddLocal::HandsFree(Who) || FVector::Dist2D(Who->GetActorLocation(), SeenAt) > 340.0)
	{
		return;
	}
	NextGrab = Now + 0.35;
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	if (!Tactile)
	{
		return;
	}
	Pusher = Who;
	OnRep_Pusher();
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	FVector Behind = SeenAt - FRotator(0.f, SeenYaw, 0.f).Vector() * Rules.Ahead;
	GroundAt(Behind, Behind.Z);
	Behind.Z += Who->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 4.0;
	if (FVector::Dist2D(Behind, Who->GetActorLocation()) > 25.0 && !Who->TeleportTo(Behind, FRotator(0.f, SeenYaw, 0.f)))
	{
		// No room behind it: he turns it round to himself
		const FVector Way = (SeenAt - Who->GetActorLocation()).GetSafeNormal2D();
		const FVector To = FVector(Who->GetActorLocation().X, Who->GetActorLocation().Y, SeenAt.Z) + Way * Rules.Ahead;
		const float Yaw = static_cast<float>(Way.Rotation().Yaw);
		if (Way.IsNearlyZero() || !Fits(To, Yaw) || !MayStand(To))
		{
			Pusher = nullptr;
			OnRep_Pusher();
			return;
		}
		Stand(To, Yaw);
	}
	LastPusher = Who;
	ToThrow = 0;
	if (!Tactile->ServerBeginSession(this))
	{
		Pusher = nullptr;
		OnRep_Pusher();
	}
	ForceNetUpdate();
}

FText ACornCart::GetInteractPrompt_Implementation() const
{
	return Pusher || Mode == ERYCornCartMode::Burst ? FText::GetEmpty() : RYUseKeys::Line(ERYUse::Take, TEXT("MISIR ARABASINI TUT"));
}

void ACornCart::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (!Pusher || PawnOf(PC) != Pusher)
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Action == ERYTactileAction::Press && Mode == ERYCornCartMode::Good)
	{
		ToThrow = FMath::Max(1, FRYCornCartRules::Get().ShotsPerClick);
	}
	else if (Action == ERYTactileAction::AltPress && Mode == ERYCornCartMode::Jammed && Now >= NextKick)
	{
		NextKick = Now + 0.4;
		Multicast_Kick();
		if (--KicksLeft <= 0)
		{
			SetMode(ERYCornCartMode::Good);
			Fire(ERYCartShot::Stone, 0.f);
		}
	}
}

void ACornCart::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (Pusher && (PawnOf(PC) == Pusher || !IsValid(Pusher) || !Pusher->GetController()))
	{
		Pusher = nullptr;
		ToThrow = 0;
		OnRep_Pusher();
		ForceNetUpdate();
	}
}

void ACornCart::LetGo(ERYTactileEndReason Reason)
{
	ACH_Prisoner* Who = Pusher;
	Pusher = nullptr;
	ToThrow = 0;
	OnRep_Pusher();
	URYTactileComponent* Tactile = IsValid(Who) ? URYTactileComponent::FindFor(Who) : nullptr;
	if (Tactile && Tactile->GetActiveStation() == this)
	{
		Tactile->ServerEndSession(Reason);
	}
	ForceNetUpdate();
}

void ACornCart::SetMode(ERYCornCartMode To)
{
	const ERYCornCartMode Before = Mode;
	Mode = To;
	if (Before != To)
	{
		OnRep_Mode(Before);
		ForceNetUpdate();
	}
}

void ACornCart::ServerTick(float DeltaSeconds)
{
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	const double Now = GetWorld()->GetTimeSeconds();
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	if (const int32 Day = Island ? Island->CurrentDay : 0; Day != DayShown)
	{
		NewDay(Day);
	}
	if (Mode == ERYCornCartMode::Burst && Now >= Until)
	{
		SetMode(ERYCornCartMode::Good);
	}
	if (Pusher)
	{
		const URYTactileComponent* Tactile = IsValid(Pusher) ? Pusher->GetTactileComponent() : nullptr;
		if (!Tactile || Tactile->GetActiveStation() != this)
		{
			LetGo(ERYTactileEndReason::Interrupted);
		}
		else if (!Follow(*Pusher, DeltaSeconds))
		{
			LetGo(ERYTactileEndReason::TooFar); // it is stuck, he has walked on
		}
	}
	if (!Pusher)
	{
		Cage.Strain = FMath::Max(0.f, Cage.Strain - DeltaSeconds / FMath::Max(0.1f, Rules.CalmSeconds)); // the motor is off
	}
	else
	{
		PipeWay = static_cast<int16>(FMath::RoundToInt(PipeFor(*Pusher)));
		if (Mode == ERYCornCartMode::Good && Pusher->GetVelocity().Size2D() > 40.0)
		{
			Strip();
		}
		if (Mode == ERYCornCartMode::Mole && Now >= Until)
		{
			SetMode(ERYCornCartMode::Good);
			Fire(ERYCartShot::Mole, 950.f);
			NextShot = Now + 0.35;
		}
		const bool bHeld = Pusher->GetTactileComponent()->IsPrimaryHeld();
		if (Mode == ERYCornCartMode::Good && Now >= NextShot && (bHeld || ToThrow > 0 || StolenInside > 0))
		{
			const float Speed = Cage.ThrowSpeed(Rules);
			if (StolenInside > 0)
			{
				--StolenInside;
				Fire(ERYCartShot::Cob, Speed);
			}
			else if (Cage.Cobs > 0)
			{
				ToThrow = FMath::Max(0, ToThrow - 1);
				Fire(Cage.TakeOne() ? ERYCartShot::Gold : ERYCartShot::Cob, Speed);
			}
			else
			{
				ToThrow = 0;
			}
			NextShot = Now + FMath::Max(0.05f, Rules.ShotSeconds);
		}
		ShoveAside();
		if (!Cage.Step(Rules, DeltaSeconds))
		{
			Blow();
		}
	}
	Cobs = static_cast<uint8>(FMath::Clamp(Cage.Cobs, 0, 255));
	Strain = static_cast<uint8>(FMath::RoundToInt(Cage.Strain * 100.f));
}

void ACornCart::NewDay(int32 Day)
{
	DayShown = Day;
	for (uint8& Bits : Stripped)
	{
		Bits = 0;
	}
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	if (!Pusher && FVector::Dist2D(SeenAt, Rules.Park) > 60.0)
	{
		Stand(FVector(Rules.Park.X, Rules.Park.Y, Rules.Park.Z), Rules.ParkYaw);
	}
}

// =====================================================================================================================
// Server: what goes in
// =====================================================================================================================

void ACornCart::Strip()
{
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	const FVector Mouth = GetMouth();
	int32 Got = 0;
	for (TActorIterator<ACornStalkHarvestActor> It(GetWorld()); It; ++It)
	{
		if (It->bHasRipeCob && FVector::Dist2D(It->GetActorLocation(), Mouth) < Rules.MouthReach)
		{
			const bool bGold = It->IsGolden();
			if (It->StripUntilTomorrow())
			{
				++Got;
				Cage.Gold += bGold ? 1 : 0;
			}
		}
	}
	const int32 Index = SquareAt(Mouth);
	if (Index != INDEX_NONE && !IsStripped(Index) && Stripped.IsValidIndex(Index / 8))
	{
		Stripped[Index / 8] |= static_cast<uint8>(1 << (Index % 8));
		const CornCartRules::FSquare Here = CornCartRules::InSquare(Rules, Field()->FieldSeed, DayShown, Index);
		Got += Here.bCob ? 1 : 0;
		if (!bNoSurprises && (Here.bStone || Here.bMole))
		{
			Swallow(Here.bMole);
		}
	}
	for (TActorIterator<AFarmMole> It(GetWorld()); It && Mode == ERYCornCartMode::Good; ++It)
	{
		if (It->IsLive() && It->GetMoleState() != EFarmMoleState::Tugging && It->GetMoleState() != EFarmMoleState::Dazed && FVector::Dist2D(It->GetActorLocation(), Mouth) < 85.0)
		{
			Swallow(true); // one that sits in its way
		}
	}
	if (Got > 0)
	{
		Cage.Cobs += Got;
		RYStats::Add(Pusher, ERYStat::Corn, Got);
	}
}

void ACornCart::Swallow(bool bMole)
{
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	if (Mode != ERYCornCartMode::Good)
	{
		return;
	}
	if (!bMole)
	{
		KicksLeft = FMath::Max(1, Rules.StoneKicks);
		SetMode(ERYCornCartMode::Jammed);
		return;
	}
	TArray<FInventoryItemData> Things, Weeds;
	const FVector Mouth = GetMouth();
	for (TActorIterator<AFarmMole> It(GetWorld()); It; ++It)
	{
		if (It->IsLive() && It->GetMoleState() != EFarmMoleState::Tugging && FVector::Dist2D(It->GetActorLocation(), Mouth) < 85.0)
		{
			Things.Append(It->StolenItems);
			It->Destroy();
			break;
		}
	}
	if (ADenseCornfieldManager* Corn = Field())
	{
		Things.Append(Corn->TakeStolen(3));
	}
	int32 Eaten = 0;
	for (const FInventoryItemData& Thing : Things)
	{
		if (Thing.ItemId == FName(TEXT("Hay")))
		{
			Eaten += FMath::Max(1, Thing.Quantity);
		}
		else
		{
			Weeds.Add(Thing);
		}
	}
	if (Pusher && Weeds.Num() > 0)
	{
		AFarmMole::SpitOut(*Pusher, Weeds);
	}
	StolenInside = FMath::Clamp(FMath::Max(Eaten, Rules.MoleCobs), 0, 12);
	Until = GetWorld()->GetTimeSeconds() + Rules.MoleSeconds;
	SetMode(ERYCornCartMode::Mole);
}

void ACornCart::Debug_Swallow(bool bMole) { Swallow(bMole); }

int32 ACornCart::Debug_Inside(const AActor* Basket) const { const ACaveOddity* O = Cast<ACaveOddity>(Basket); return O ? O->GetInside() : 0; }

void ACornCart::ShoveAside()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextShove || !Pusher || Pusher->GetVelocity().Size2D() < 60.0)
	{
		return;
	}
	NextShove = Now + 0.3;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const FVector On = GetActorTransform().InverseTransformPosition(It->GetActorLocation());
		if (*It != Pusher && !It->IsSeated() && !It->GetAttachParentActor() && FMath::Abs(On.X) < 125.0 && FMath::Abs(On.Y) < 68.0 && FMath::Abs(On.Z) < 190.0)
		{
			It->LaunchCharacter(GetActorRightVector() * (On.Y < 0.0 ? -280.0 : 280.0) + FVector(0.0, 0.0, 130.0), true, false);
		}
	}
}

// =====================================================================================================================
// Server: what comes out
// =====================================================================================================================

void ACornCart::Fire(ERYCartShot Kind, float Speed)
{
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	if (Kind == ERYCartShot::Stone)
	{
		const FVector Out = FRotator(0.f, SeenYaw, 0.f).Vector();
		Multicast_Shot(GetMouth() + FVector(0.0, 0.0, 50.0), Out * 430.0 + FVector(0.0, 0.0, 300.0), static_cast<uint8>(Kind));
		return;
	}
	const FTransform Pipe = PipeFoot();
	const FRotator Looks = Pusher ? Aim(Pusher) : GetActorRotation();
	const float Pitch = FMath::Clamp(FRotator::NormalizeAxis(Looks.Pitch) + Rules.Lift, -12.f, 68.f) + FMath::FRandRange(-Rules.Stray, Rules.Stray) * 0.6f;
	const float Yaw = SeenYaw + PipeWay + FMath::FRandRange(-Rules.Stray, Rules.Stray);
	Multicast_Shot(Pipe.TransformPosition(PipeEnd), FRotator(Pitch, Yaw, 0.f).Vector() * Speed, static_cast<uint8>(Kind));
}

void ACornCart::Blow()
{
	ACH_Prisoner* Who = Pusher;
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	const int32 Count = Cage.Cobs;
	Cage = FRYCornCage();
	StolenInside = 0;
	Until = GetWorld()->GetTimeSeconds() + Rules.BurstSeconds;
	SetMode(ERYCornCartMode::Burst);
	LetGo(ERYTactileEndReason::Interrupted);
	Multicast_Burst(GetActorTransform().TransformPosition(FVector(-2.0, 0.0, 105.0)), FMath::Rand(), static_cast<uint8>(FMath::Clamp(Count, 0, 40)));
	if (IsValid(Who))
	{
		Who->LaunchCharacter(GetActorForwardVector().GetSafeNormal2D() * -Rules.ShoveBack + FVector(0.0, 0.0, Rules.ShoveUp), true, true);
		OddLocal::Tell(Who, TEXT("Kafes patladı!"), ENotifySeverity::Warning);
	}
}

void ACornCart::Lie(const FShot& Shot, const FVector& At, const FVector& Toss)
{
	if (Shot.Kind == ERYCartShot::Mole)
	{
		AFarmMole::DigInAt(GetWorld(), At, static_cast<float>(Shot.Speed.Rotation().Yaw));
		return;
	}
	const FRotator Facing(0.f, Shot.Turn.Yaw, 0.f);
	ACaveOddity::PopGoods(GetWorld(), Shot.Kind == ERYCartShot::Stone ? Goods(TEXT("Stone"), TEXT("Taş"), 1) : Corn(1), At + FVector(0.0, 0.0, 9.0), Toss, &Facing);
}

bool ACornCart::Lands(const FShot& Shot, const FVector& From, const FVector& To)
{
	const bool bCob = Shot.Kind == ERYCartShot::Cob || Shot.Kind == ERYCartShot::Gold;
	const double Now = GetWorld()->GetTimeSeconds();
	const int32 Worth = Shot.Kind == ERYCartShot::Gold ? FMath::Max(1, FCornPullRow::Get().GoldWorth) : 1;
	auto Praise = [&](const APawn* Catcher)
	{
		if (Shot.Kind == ERYCartShot::Gold)
		{
			const FString Text = FString::Printf(TEXT("Altın koçan havada yakalandı! +%d Mısır"), Worth);
			OddLocal::Tell(LastPusher.Get(), Text, ENotifySeverity::Success);
			if (Catcher && Catcher != LastPusher.Get())
			{
				OddLocal::Tell(Catcher, Text, ENotifySeverity::Success);
			}
		}
	};
	if (bCob)
	{
		if (ACaveOddity* Basket = BasketAt(GetWorld(), From, To))
		{
			Basket->PutIn(Corn(Worth), Worth > 1);
			Praise(HolderOf(Basket));
			return true;
		}
		if (ATuktuk* Tuktuk = BedAt(GetWorld(), To, Shot.Speed))
		{
			for (int32 i = 0; i < Worth; ++i)
			{
				ACaveOddity* Piece = ACaveOddity::PopGoods(GetWorld(), Corn(1), To + FVector(0.0, 0.0, 12.0 * i), FVector::ZeroVector);
				if (Piece && Tuktuk->HasRoom())
				{
					Tuktuk->Stow(Piece, &To);
				}
			}
			Praise(nullptr);
			return true;
		}
		for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
		{
			ACharacter* Who = *It;
			if ((Who == LastPusher.Get() && Shot.Age < 0.6f) || Who->IsHidden())
			{
				continue;
			}
			const FVector Middle = Who->GetActorLocation();
			const FVector Near = FMath::ClosestPointOnSegment(Middle, From, To);
			if (FVector::Dist2D(Near, Middle) > Who->GetCapsuleComponent()->GetScaledCapsuleRadius() + 6.0 || FMath::Abs(Near.Z - Middle.Z) > Who->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 8.0)
			{
				continue;
			}
			Multicast_Bonk(Near);
			double& Last = HitAt.FindOrAdd(Who, -100.0);
			if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(Who))
			{
				if (Now - Last > 6.0 && LastPusher.IsValid())
				{
					Last = Now;
					Multicast_HatOff(Guard, Shot.Speed.GetSafeNormal2D() * 260.0 + FVector(0.0, 0.0, 380.0));
					Guard->ProvokeByPrisoner(LastPusher.Get());
				}
			}
			else if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Who); Prisoner && Now - Last > 0.5 && !Prisoner->IsSeated() && !Prisoner->GetAttachParentActor())
			{
				Last = Now;
				Prisoner->LaunchCharacter(Shot.Speed.GetSafeNormal2D() * 190.0 + FVector(0.0, 0.0, 90.0), false, false);
			}
			Lie(Shot, Near, Shot.Speed * -0.12 + FVector(0.0, 0.0, 120.0));
			return true;
		}
	}
	FHitResult Hit;
	if (HitsGround(this, From, To, Hit))
	{
		Lie(Shot, Hit.ImpactPoint + Hit.ImpactNormal * 4.0, Shot.Speed.MirrorByVector(Hit.ImpactNormal) * 0.22);
		return true;
	}
	if (Shot.Age > 7.f)
	{
		return true; // into the sea
	}
	return false;
}

// =====================================================================================================================
// Every machine: things in the air
// =====================================================================================================================

void ACornCart::Multicast_Shot_Implementation(FVector_NetQuantize10 From, FVector_NetQuantize10 Speed, uint8 Kind)
{
	const ERYCartShot What = static_cast<ERYCartShot>(FMath::Min<uint8>(Kind, static_cast<uint8>(ERYCartShot::Stone)));
	AddShot(From, Speed, What);
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	if (What == ERYCartShot::Stone)
	{
		Jolt = 1.f;
		return;
	}
	static USoundBase* Pop = nullptr;
	Pop = Pop ? Pop : URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SFX_Mole_Pop.SFX_Mole_Pop"));
	const float Hard = FMath::GetMappedRangeValueClamped(FVector2f(600.f, 1600.f), FVector2f(0.f, 1.f), static_cast<float>(Speed.Size()));
	URYTactileFX::Sound(this, Pop, ERYProcSfx::Thud, From, What == ERYCartShot::Mole ? 0.9f : 0.42f + 0.2f * Hard, What == ERYCartShot::Mole ? 0.62f : 0.95f + 0.25f * Hard + FMath::FRandRange(-0.05f, 0.05f));
	FRYBurstParams Bits = FRYBurstParams::Chips(HuskColor, 2);
	Bits.Speed = 160.f;
	Bits.LightIntensity = 0.f;
	URYTactileFX::Burst(this, From, FVector(Speed).GetSafeNormal(), Bits);
	Kickback = 1.f;
	if (What == ERYCartShot::Mole)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, From, 0.9f, 0.9f);
	}
}

void ACornCart::Multicast_Burst_Implementation(FVector_NetQuantize10 From, int32 Seed, uint8 Count)
{
	FRandomStream Rng(Seed);
	for (int32 i = 0; i < Count; ++i)
	{
		const FVector Way = FRotator(0.f, 360.f * (i + Rng.FRand() * 0.8f) / Count, 0.f).Vector();
		AddShot(FVector(From) + Way * 30.0, Way * Rng.FRandRange(140.f, 520.f) + FVector(0.0, 0.0, Rng.FRandRange(430.f, 820.f)), ERYCartShot::Cob);
	}
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	Jolt = 1.6f;
	static USoundBase* Clank = nullptr;
	static USoundBase* Pop = nullptr;
	Clank = Clank ? Clank : URYTactileFX::FindSound(TEXT("/Game/Audio/Gym/SFX_Gym_Clank_01.SFX_Gym_Clank_01"));
	Pop = Pop ? Pop : URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SFX_Mole_Pop.SFX_Mole_Pop"));
	URYTactileFX::Sound(this, Clank, ERYProcSfx::Crack, From, 1.f, 0.7f);
	URYTactileFX::Sound(this, Pop, ERYProcSfx::Thud, From, 1.f, 0.5f);
	URYTactileFX::Burst(this, From, FVector::UpVector, FRYBurstParams::Chips(HuskColor, 18));
	URYTactileFX::ShakeNearby(this, From, 900.f, 0.7f);
	if (ARYSmokeField* Smoke = ARYSmokeField::Get(this))
	{
		for (int32 i = 0; i < 9; ++i)
		{
			FRYSmokePuff P;
			P.At = FVector(From) + FMath::VRand() * 20.0;
			P.Speed = FMath::VRand() * 130.0 + FVector(0.0, 0.0, 90.0);
			P.Size = 16.f;
			P.EndSize = 95.f;
			P.Life = FMath::FRandRange(1.2f, 2.f);
			P.Opacity = 0.34f;
			P.Tint = FLinearColor(0.72f, 0.70f, 0.62f);
			Smoke->Add(P);
		}
	}
}

void ACornCart::Multicast_Kick_Implementation()
{
	Jolt = 1.f;
	static USoundBase* Kick = nullptr;
	static USoundBase* Clank = nullptr;
	Kick = Kick ? Kick : URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SFX_Ball_Kick_01.SFX_Ball_Kick_01"));
	Clank = Clank ? Clank : URYTactileFX::FindSound(TEXT("/Game/Audio/Gym/SFX_Gym_Clank_02.SFX_Gym_Clank_02"));
	URYTactileFX::Sound(this, Kick, ERYProcSfx::Thud, GetActorLocation(), 0.8f, 0.8f);
	URYTactileFX::Sound(this, Clank, ERYProcSfx::Thud, GetActorLocation(), 0.5f, 1.1f);
	URYTactileFX::Kick(Pusher, 0.7f);
}

void ACornCart::Multicast_Bonk_Implementation(FVector_NetQuantize10 At)
{
	static USoundBase* Whack = nullptr;
	Whack = Whack ? Whack : URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SFX_Mole_Whack_02.SFX_Mole_Whack_02"));
	URYTactileFX::Sound(this, Whack, ERYProcSfx::Thud, At, 0.8f, 1.15f);
	URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Chips(HuskColor, 4));
}

void ACornCart::Multicast_HatOff_Implementation(AAI_GuardPatrol* Guard, FVector_NetQuantize10 Speed)
{
	const UCOMP_Avatar* Avatar = Guard && URYTactileFX::ShowsCosmetics(this) ? UCOMP_Avatar::Of(Guard->GetMesh()) : nullptr;
	USkeletalMeshComponent* Worn = Avatar ? Avatar->GetPart(ERYAvatarSlot::Hat) : nullptr;
	if (!Worn || !Worn->GetSkeletalMeshAsset() || !Worn->IsVisible() || Hats.ContainsByPredicate([Worn](const FHat& H) { return H.Worn == Worn; }))
	{
		return;
	}
	USkeletalMeshComponent* Loose = NewObject<USkeletalMeshComponent>(this);
	Loose->SetupAttachment(Foot);
	Loose->SetUsingAbsoluteLocation(true);
	Loose->SetUsingAbsoluteRotation(true);
	Loose->SetUsingAbsoluteScale(true);
	Loose->SetSkeletalMeshAsset(Worn->GetSkeletalMeshAsset());
	for (int32 i = 0; i < Worn->GetNumMaterials(); ++i)
	{
		Loose->SetMaterial(i, Worn->GetMaterial(i));
	}
	Loose->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Loose->SetCanEverAffectNavigation(false);
	Loose->RegisterComponent();
	FHat& Hat = Hats.AddDefaulted_GetRef();
	Hat.Worn = Worn;
	Hat.Loose = Loose;
	Hat.Middle = Worn->GetSkeletalMeshAsset()->GetBounds().Origin; // nobody poses it: it stays where the model has it
	Hat.At = Guard->GetActorLocation() + FVector(0.0, 0.0, Guard->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	Hat.Speed = Speed;
	Hat.Turn = Guard->GetActorRotation();
	Worn->SetVisibility(false);
	StepHats(0.f);
}

void ACornCart::StepHats(float DeltaSeconds)
{
	for (int32 i = Hats.Num() - 1; i >= 0; --i)
	{
		FHat& Hat = Hats[i];
		Hat.Age += DeltaSeconds;
		if (Hat.Age > HatSeconds || !Hat.Loose.IsValid() || !Hat.Worn.IsValid())
		{
			if (Hat.Worn.IsValid())
			{
				Hat.Worn->SetVisibility(true);
			}
			if (Hat.Loose.IsValid())
			{
				Hat.Loose->DestroyComponent();
			}
			Hats.RemoveAt(i);
			continue;
		}
		if (!Hat.bLies)
		{
			const FVector From = Hat.At;
			CornCartRules::Fly(Hat.At, Hat.Speed, FMath::Min(DeltaSeconds, 0.05f));
			Hat.Turn += FRotator(310.f, 420.f, 0.f) * DeltaSeconds;
			FHitResult Hit;
			if (HitsGround(this, From, Hat.At - FVector(0.0, 0.0, 6.0), Hit))
			{
				Hat.bLies = true;
				Hat.At = Hit.ImpactPoint + FVector(0.0, 0.0, 6.0);
				Hat.Turn = FRotator(8.f, Hat.Turn.Yaw, 14.f);
			}
			Hat.Loose->SetWorldTransform(FTransform(-Hat.Middle) * FTransform(Hat.Turn, Hat.At, Hat.Worn->GetComponentScale()));
		}
	}
}

void ACornCart::AddShot(const FVector& From, const FVector& Speed, ERYCartShot Kind)
{
	FShot& Shot = Shots.AddDefaulted_GetRef();
	Shot.At = From;
	Shot.Speed = Speed;
	Shot.Kind = Kind;
	Shot.Turn = Speed.Rotation() + FRotator(0.f, 90.f, 0.f);
	Shot.Spin = Kind == ERYCartShot::Mole ? FRotator(420.f, 0.f, 0.f) : FRotator(FMath::FRandRange(-260.f, 260.f), FMath::FRandRange(-160.f, 160.f), FMath::FRandRange(400.f, 760.f));
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	if (Kind == ERYCartShot::Mole)
	{
		MoleLook->SetWorldTransform(FTransform(Shot.Turn, From, FVector(0.72)));
		MoleLook->SetVisibility(true, true);
		return;
	}
	for (int32 i = 0; i < Pool.Num() && Shot.Look == INDEX_NONE; ++i)
	{
		Shot.Look = Pool[i]->IsVisible() ? INDEX_NONE : i;
	}
	if (Shot.Look == INDEX_NONE && Pool.Num() < 48)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetupAttachment(Foot);
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->SetUsingAbsoluteScale(true);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(false);
		C->RegisterComponent();
		Shot.Look = Pool.Add(C);
	}
	if (Shot.Look != INDEX_NONE)
	{
		UStaticMeshComponent* C = Pool[Shot.Look];
		C->EmptyOverrideMaterials();
		C->SetStaticMesh(Kind == ERYCartShot::Stone ? StoneMesh : CobMesh);
		if (Kind == ERYCartShot::Gold)
		{
			URYTactileFX::Paint(C, FLinearColor(1.f, 0.62f, 0.08f), 2.2f);
		}
		C->SetWorldTransform(FTransform(Shot.Turn, From, FVector(Kind == ERYCartShot::Stone ? 0.8 : 1.0)));
		C->SetVisibility(true);
	}
}

bool ACornCart::SeemsOver(const FVector& From, const FVector& To, const FVector& Speed) const
{
	FHitResult Hit;
	return BasketAt(GetWorld(), From, To) || BedAt(GetWorld(), To, Speed) || HitsGround(this, From, To, Hit);
}

void ACornCart::StepShots(float DeltaSeconds)
{
	const float Whole = FMath::Min(DeltaSeconds, 0.2f);
	for (int32 i = Shots.Num() - 1; i >= 0; --i)
	{
		bool bOver = false;
		for (float Left = Whole; Left > 0.f && !bOver; Left -= 1.f / 60.f)
		{
			const float Step = FMath::Min(Left, 1.f / 60.f);
			const FVector From = Shots[i].At;
			Shots[i].Age += Step;
			CornCartRules::Fly(Shots[i].At, Shots[i].Speed, Step);
			const FShot Now = Shots[i]; // what lands may bring further shots
			bOver = HasAuthority() ? Lands(Now, From, Now.At) : (Now.Age > 7.f || SeemsOver(From, Now.At, Now.Speed));
		}
		FShot& Shot = Shots[i];
		Shot.Turn += Shot.Spin * Whole;
		USceneComponent* Look = Shot.Kind == ERYCartShot::Mole ? static_cast<USceneComponent*>(MoleLook.Get()) : (Pool.IsValidIndex(Shot.Look) ? Pool[Shot.Look].Get() : nullptr);
		if (Look)
		{
			Look->SetWorldLocationAndRotation(Shot.At, Shot.Turn);
			if (bOver)
			{
				Look->SetVisibility(false, true);
			}
		}
		if (Shot.Kind == ERYCartShot::Gold && Look && GetWorld()->GetTimeSeconds() >= NextSpark)
		{
			NextSpark = GetWorld()->GetTimeSeconds() + 0.05;
			FRYBurstParams Bits = FRYBurstParams::Sparks(2);
			Bits.Color = FLinearColor(1.f, 0.72f, 0.2f);
			Bits.LightIntensity = 0.f;
			Bits.Speed = 60.f;
			URYTactileFX::Burst(this, Shot.At, -Shot.Speed.GetSafeNormal(), Bits);
		}
		if (bOver)
		{
			Shots.RemoveAt(i);
		}
	}
}

// =====================================================================================================================
// Every machine: how it looks and sounds
// =====================================================================================================================

void ACornCart::OnRep_Stripped() {} // ShowStripped looks every frame, the corn may come later than this

void ACornCart::OnRep_Mode(ERYCornCartMode Before)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	if (Mode == ERYCornCartMode::Jammed)
	{
		Jolt = 1.3f;
		static USoundBase* Clank = nullptr;
		Clank = Clank ? Clank : URYTactileFX::FindSound(TEXT("/Game/Audio/Gym/SFX_Gym_Clank_03.SFX_Gym_Clank_03"));
		URYTactileFX::Sound(this, Clank, ERYProcSfx::Crack, GetMouth(), 0.9f, 0.85f);
		URYTactileFX::Burst(this, GetMouth() + FVector(0.0, 0.0, 45.0), FVector::UpVector, FRYBurstParams::Sparks(8));
		URYTactileFX::Kick(Pusher, 0.8f);
	}
	else if (Mode == ERYCornCartMode::Mole)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, GetMouth(), 0.9f, 1.1f);
		URYTactileFX::Burst(this, GetMouth() + FVector(0.0, 0.0, 30.0), FVector::UpVector, FRYBurstParams::Dust());
	}
}

void ACornCart::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority())
	{
		ServerTick(DeltaSeconds);
	}
	else if (IsValid(Pusher) && Pusher->IsLocallyControlled())
	{
		// On his own machine it goes with his feet; the server's word only pulls at it gently
		Follow(*Pusher, DeltaSeconds);
		const float Off = FMath::FindDeltaAngleDegrees(SeenYaw, Heading / HeadingSteps);
		if (Pusher->GetVelocity().Size2D() < 30.0 && FMath::Abs(Off) > 1.f)
		{
			Stand(SeenAt, SeenYaw + Off * FMath::Min(1.f, DeltaSeconds * 4.f));
		}
	}
	else if (bPlaced)
	{
		const float To = Heading / HeadingSteps;
		if (!SeenAt.Equals(Where, 0.5) || FMath::Abs(FMath::FindDeltaAngleDegrees(SeenYaw, To)) > 0.2f)
		{
			Stand(FMath::VInterpTo(SeenAt, Where, DeltaSeconds, 12.f), SeenYaw + FMath::FindDeltaAngleDegrees(SeenYaw, To) * FMath::Min(1.f, DeltaSeconds * 12.f));
		}
	}
	StepShots(DeltaSeconds);
	if (URYTactileFX::ShowsCosmetics(this))
	{
		StepHats(DeltaSeconds);
		ShowStripped();
		ShowCart(DeltaSeconds);
		ShowSound(DeltaSeconds);
		ShowHands();
	}
}

void ACornCart::ShowCart(float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bRuns = Pusher && Mode != ERYCornCartMode::Burst;
	const FVector Fwd = FRotator(0.f, SeenYaw, 0.f).Vector();
	const double Step = (SeenAt - LastAt) | Fwd;
	LastAt = SeenAt;
	Pace = FMath::FInterpTo(Pace, DeltaSeconds > 0.f ? static_cast<float>(FMath::Clamp(Step / DeltaSeconds, -400.0, 400.0)) : 0.f, DeltaSeconds, 8.f);

	Rolled = FMath::Fmod(Rolled + static_cast<float>(FMath::RadiansToDegrees(FMath::Clamp(Step, -40.0, 40.0) / WheelRadius)), 360.f);
	WheelLeft->SetRelativeRotation(FRotator(-Rolled, 0.f, 0.f));
	WheelRight->SetRelativeRotation(FRotator(Rolled, 180.f, 0.f));

	const float Spins = !bRuns || Mode == ERYCornCartMode::Jammed ? 0.f : 260.f + 420.f * FMath::Clamp(FMath::Abs(Pace) / 250.f, 0.f, 1.f);
	Turned = FMath::Fmod(Turned + Spins * DeltaSeconds, 360.f);
	auto Roller = [this](UStaticMeshComponent* C, double Side)
	{
		const FVector Back = RollerBack * FVector(1.0, Side, 1.0), Front = RollerFront * FVector(1.0, Side, 1.0);
		C->SetRelativeLocationAndRotation(Back, FRotationMatrix::MakeFromX(Front - Back).ToQuat() * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Turned * Side)));
	};
	Roller(RollerLeft, -1.0);
	Roller(RollerRight, 1.0);

	const bool bMine = Pusher && Pusher->IsLocallyControlled();
	const float WantPipe = bMine ? PipeFor(*Pusher) : static_cast<float>(PipeWay);
	SeenPipe += FMath::FindDeltaAngleDegrees(SeenPipe, WantPipe) * FMath::Min(1.f, DeltaSeconds * (bMine ? 22.f : 12.f));
	Kickback = FMath::Max(0.f, Kickback - DeltaSeconds * 7.f);
	CartPipe->SetRelativeLocationAndRotation(PipePivot, FRotator(7.f * Kickback, SeenPipe, 0.f));

	// It trembles with the motor, shakes when it is too full, and jumps about with a mole inside
	Jolt = FMath::Max(0.f, Jolt - DeltaSeconds * 3.5f);
	const float Tight = Strain / 100.f;
	const float Shakes = (bRuns ? 0.18f + 0.12f * FMath::Clamp(FMath::Abs(Pace) / 250.f, 0.f, 1.f) + (Tight > 0.f ? 0.5f + 2.2f * Tight : 0.f) + (Mode == ERYCornCartMode::Mole ? 2.4f : 0.f) : 0.f) + 2.5f * Jolt;
	const FVector T = URYTactileFX::Tremor(static_cast<float>(FMath::Fmod(Now, 1000.0)), Shakes, 5.f);
	Shaker->SetRelativeLocationAndRotation(FVector(T.X * 0.5, T.Y * 0.5, FMath::Abs(T.Z) * 0.6), FRotator(static_cast<float>(T.Z * 0.35), 0.f, static_cast<float>(T.Y * 0.55)));

	if (ShownCobs != Cobs)
	{
		if (Cobs > ShownCobs && ShownCobs >= 0)
		{
			const FVector Mouth = GetMouth() + FVector(0.0, 0.0, 55.0);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Mouth, 0.35f, FMath::FRandRange(1.05f, 1.3f));
			FRYBurstParams Bits = FRYBurstParams::Chips(HuskColor, 6);
			Bits.LightIntensity = 0.f;
			URYTactileFX::Burst(this, Mouth, FVector::UpVector, Bits);
		}
		ShownCobs = Cobs;
		const int32 Count = FMath::Min<int32>(Cobs, MostHeap);
		while (Heap->GetInstanceCount() > Count)
		{
			Heap->RemoveInstance(Heap->GetInstanceCount() - 1);
		}
		while (Heap->GetInstanceCount() < Count)
		{
			// Six to a layer, crosswise, a little untidy
			const int32 i = Heap->GetInstanceCount();
			FRandomStream Rng(i * 977 + 3);
			const int32 Layer = i / 6, Place = i % 6;
			const FVector At = Layer % 2 == 0 ? FVector(-27.0 + 27.0 * (Place % 3), Place < 3 ? -16.0 : 16.0, 0.0) : FVector(Place < 3 ? -19.0 : 19.0, -20.0 + 20.0 * (Place % 3), 0.0);
			Heap->AddInstance(FTransform(FRotator(Rng.FRandRange(-13.f, 13.f), (Layer % 2 == 0 ? 0.f : 90.f) + Rng.FRandRange(-24.f, 24.f), Rng.FRandRange(0.f, 360.f)),
				At + FVector(Rng.FRandRange(-3.f, 3.f), Rng.FRandRange(-3.f, 3.f), 61.0 + 12.0 * Layer), FVector(1.12)));
		}
	}

	if (bRuns && Now >= NextSmoke)
	{
		NextSmoke = Now + (Tight > 0.f || Mode == ERYCornCartMode::Mole ? 0.11 : 0.3);
		if (ARYSmokeField* Smoke = ARYSmokeField::Get(this))
		{
			const float Grey = Tight > 0.f ? 0.3f : 0.55f;
			FRYSmokePuff P;
			P.At = Shaker->GetComponentTransform().TransformPosition(Exhaust);
			P.Speed = FVector(0.0, 0.0, 55.0) - Fwd * 25.0 + FMath::VRand() * 10.0;
			P.Rise = 18.f;
			P.Size = 4.f;
			P.EndSize = 24.f + 14.f * Tight;
			P.Life = FMath::FRandRange(0.8f, 1.3f);
			P.Opacity = 0.16f + 0.22f * Tight;
			P.Tint = FLinearColor(Grey, Grey, Grey * 1.03f);
			Smoke->Add(P);
		}
	}
}

void ACornCart::ShowSound(float DeltaSeconds)
{
	const bool bRuns = Pusher && Mode != ERYCornCartMode::Burst && Mode != ERYCornCartMode::Jammed;
	const float Tight = Strain / 100.f;
	Rev = FMath::FInterpTo(Rev, bRuns ? 0.45f + 0.3f * FMath::Clamp(FMath::Abs(Pace) / 250.f, 0.f, 1.f) + 0.45f * Tight + (Mode == ERYCornCartMode::Mole ? 0.35f : 0.f) : 0.f, DeltaSeconds, bRuns ? 5.f : 9.f);
	if (bRuns && !MotorSound->IsPlaying())
	{
		MotorSound->Play();
	}
	else if (!bRuns && Rev < 0.05f && MotorSound->IsPlaying())
	{
		MotorSound->Stop();
	}
	if (MotorSound->IsPlaying())
	{
		MotorSound->SetPitchMultiplier(0.75f + 0.7f * Rev);
		MotorSound->SetVolumeMultiplier(FMath::Clamp(0.55f * Rev + 0.05f, 0.f, 0.65f));
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (bRuns && Tight > 0.02f && Now >= NextSqueal)
	{
		NextSqueal = Now + FMath::Lerp(1.3f, 0.28f, Tight);
		static USoundBase* Squeal = nullptr;
		Squeal = Squeal ? Squeal : URYTactileFX::FindSound(TEXT("/Game/Audio/Dorm/SFX_Dorm_TapSqueak.SFX_Dorm_TapSqueak"));
		URYTactileFX::Sound(this, Squeal, ERYProcSfx::Strain, GetActorLocation() + FVector(0.0, 0.0, 80.0), 0.35f + 0.4f * Tight, 0.75f + 0.5f * Tight);
	}
}

void ACornCart::ShowHands()
{
	if (!IsValid(Pusher))
	{
		return;
	}
	const FTransform Seen = Shaker->GetComponentTransform();
	if (Pusher->GetCarryComponent()->IsShownOnBody())
	{
		Pusher->GetCarryComponent()->HoldInBodyHandsAt(FVector(4.0, Grips.Y, 4.0), Seen.TransformPosition(FVector(Grips.X, 0.0, Grips.Z)));
	}
	URYFirstPersonHands* Hands = Pusher->IsLocallyControlled() && !Pusher->IsThirdPerson() ? Pusher->GetFirstPersonHands() : nullptr;
	TInlineComponentArray<UCameraComponent*> Cameras(Pusher);
	UCameraComponent* const* Eyes = Cameras.FindByPredicate([](const UCameraComponent* C) { return C->GetFName() == TEXT("FirstPersonCamera"); });
	if (!Hands || !Eyes)
	{
		return;
	}
	const FTransform View = (*Eyes)->GetComponentTransform();
	for (int32 Hand = 0; Hand < 2; ++Hand)
	{
		// As with a wheelbarrow: thumbs forward, palms inward, so that the hand goes on where the arm comes from
		const double Side = Hand == FRYHandRig::Left ? -1.0 : 1.0;
		const FVector Thumb = View.InverseTransformVectorNoScale(Seen.TransformVectorNoScale(FVector(0.93, 0.0, 0.36)));
		const FVector Palm = View.InverseTransformVectorNoScale(Seen.TransformVectorNoScale(FVector(0.0, -Side, 0.0)));
		Hands->HoldSmall(Hand, ERYHandPose::Grip, FTransform(FRotationMatrix::MakeFromZX(Thumb, Palm).ToQuat(), View.InverseTransformPositionNoScale(Seen.TransformPosition(Grips * FVector(1.0, Side, 1.0)))), true);
	}
}

// =====================================================================================================================
// The one who pushes it (his own machine)
// =====================================================================================================================

void ACornCart::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	LocalSince = GetWorld()->GetTimeSeconds();
	if (APlayerController* PC = Prisoner ? Cast<APlayerController>(Prisoner->GetController()) : nullptr)
	{
		PC->SetControlRotation(FRotator(-9.f, HasAuthority() ? SeenYaw : Heading / HeadingSteps, 0.f));
	}
}

bool ACornCart::TactileLocalKey(ACH_Prisoner* Prisoner, const FKey& Key)
{
	return Key == EKeys::SpaceBar || Key == EKeys::LeftControl; // nobody jumps or crouches with a cart in his hands
}

bool ACornCart::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	Out.bSigns = true;
	if (Mode == ERYCornCartMode::Jammed)
	{
		Out.MouseSign = ERYMouseSign::Right;
		Out.SignWord = INVTEXT("TEKMELE");
		Out.SignTone = ERYTactileHudTone::Warn;
		Out.bSignNow = true;
	}
	else if (Mode == ERYCornCartMode::Good && (Strain > 0 || (Cobs > 0 && GetWorld()->GetTimeSeconds() - LocalSince < 40.0)))
	{
		// The cage itself shows how full it is; the sign only says what empties it
		Out.MouseSign = ERYMouseSign::Left;
		Out.SignWord = INVTEXT("PÜSKÜRT");
		Out.SignTone = Strain > 0 ? ERYTactileHudTone::Bad : ERYTactileHudTone::Neutral;
		Out.bSignNow = Strain > 0;
	}
	return true;
}
