// Rocket Yard - G-216: the part of ARocketSiteBase for the scaffold round the rocket: what one walks on and leans at (the model of
// Tools/Blender/build_rocket_delivery_g216.py has no collision), and the planks that fold up for the launch.
// All in rocket space (cm): z 0 = the pad's top, the cave's floor at -65, the door looks along +Y, the stairs stand at +X.
#include "Escape/RocketSiteBase.h"

#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketScaffold
{
	constexpr float Ground = -65.f;
	constexpr float Decks[] = { 205.f, 440.f, 675.f };
	constexpr float Inner = 335.f, Outer = 455.f; // from the middle to the sides of the eight-sided ring
	constexpr float Rail = 100.f;
	/** The stairs: two lanes, landings at both ends */
	constexpr float LaneIn = 455.f, LaneMid = 555.f, LaneOut = 655.f, Turn = 85.f, End = 195.f;

	/** The plank of each deck: its side of the ring (degrees), width and how far it reaches in */
	struct FFlap { float Angle, Wide, Long; };
	constexpr FFlap Flaps[] = { { 90.f, 150.f, 117.f }, { 135.f, 150.f, 110.f }, { 90.f, 130.f, 185.f } };
	constexpr float FoldAngle = 98.f, FoldTime = 1.2f;
	/** The door begins to shut so long before lift-off, the planks with it (RocketSiteBase.cpp: DoorShutTime) */
	constexpr float FoldBefore = 1.6f;
}

void ARocketSiteBase::BuildScaffold()
{
	using namespace RocketScaffold;
	auto Model = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Rocket/Delivery/%s.%s"), Name, Name)).Object;
	};
	auto Mesh = [this](const FString& Name, UStaticMesh* Asset)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*Name);
		C->SetupAttachment(PadRoot);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Asset);
		C->SetCollisionProfileName(TEXT("NoCollision"));
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		return C;
	};
	// Floors stop everything, rails only bodies: a look and a thrown thing go through between the bars
	auto Box = [this](const FString& Name, USceneComponent* Parent, const FVector& Middle, const FVector& Half, const FRotator& Rot, bool bFloor)
	{
		UBoxComponent* C = CreateDefaultSubobject<UBoxComponent>(*Name);
		C->SetupAttachment(Parent);
		C->SetMobility(EComponentMobility::Movable);
		C->SetRelativeLocationAndRotation(Middle, Rot);
		C->SetBoxExtent(Half);
		C->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		C->SetCollisionObjectType(ECC_WorldStatic);
		C->SetCollisionResponseToAllChannels(bFloor ? ECR_Block : ECR_Ignore);
		C->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		C->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		return C;
	};
	int32 Number = 0;
	auto Floor = [&](const FVector& Middle, const FVector& Half, const FRotator& Rot)
	{
		ScaffoldBoxes.Add(Box(FString::Printf(TEXT("ScafFloor_%02d"), Number++), PadRoot, Middle, Half, Rot, true));
	};
	int32 Rails = 0;
	/** A wall for bodies from A to B (x, y), from the height Low, Rail high or up to High */
	auto Wall = [&](const FVector2D& A, const FVector2D& B, float Low, float High)
	{
		const FVector2D Mid = (A + B) * 0.5, Way = B - A;
		ScaffoldBoxes.Add(Box(FString::Printf(TEXT("ScafRail_%02d"), Rails++), PadRoot, FVector(Mid.X, Mid.Y, (Low + High) * 0.5), FVector(Way.Size() * 0.5, 3.0, (High - Low) * 0.5),
			FRotator(0.0, FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X)), 0.0), false));
	};

	ScaffoldMesh = Mesh(TEXT("ScaffoldMesh"), Model(TEXT("SM_RocketScaffold")));

	// Four of the lanterns on it give light: the way in, the stairs, and outside where the helicopter's load lands. Cheap ones: no shadows
	int32 Lit = 0;
	for (const FVector& Flame : { FVector(669.0, -209.0, 129.0), FVector(669.0, 209.0, 482.0), FVector(-473.0, -196.0, 366.0), FVector(-196.0, 473.0, 734.0) })
	{
		UPointLightComponent* L = CreateDefaultSubobject<UPointLightComponent>(*FString::Printf(TEXT("ScafLantern_%d"), Lit++));
		L->SetupAttachment(PadRoot);
		L->SetMobility(EComponentMobility::Movable);
		L->SetRelativeLocation(Flame);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetIntensity(9.f);
		L->SetAttenuationRadius(750.f);
		L->SetLightColor(FLinearColor(1.f, 0.62f, 0.3f));
		L->SetSourceRadius(6.f);
		L->SetCastShadows(false);
		L->MaxDrawDistance = 5000.f;
		L->MaxDistanceFadeRange = 800.f;
	}

	const double Corner = FMath::Tan(UE_DOUBLE_PI / 8.0);
	for (int32 D = 0; D < 3; ++D)
	{
		const float Top = Decks[D];
		for (int32 Side = 0; Side < 8; ++Side)
		{
			const double Angle = Side * 45.0;
			const FVector Out = FRotator(0.0, Angle, 0.0).Vector(), Along(-Out.Y, Out.X, 0.0);
			Floor(Out * (Inner + Outer) * 0.5 + FVector(0.0, 0.0, Top - 5.0), FVector((Outer - Inner) * 0.5, Outer * Corner, 5.0), FRotator(0.0, Angle, 0.0));
			auto Edge = [&](double Far, double From, double To)
			{
				Wall(FVector2D(Out * Far + Along * From), FVector2D(Out * Far + Along * To), Top, Top + Rail);
			};
			const double HalfOut = Outer * Corner, HalfIn = Inner * Corner;
			if (Side == 0)
			{
				Edge(Outer, -Turn, HalfOut); // open at the landing of the stairs (y -195 .. -85)
			}
			else
			{
				Edge(Outer, -HalfOut, HalfOut);
			}
			if (static_cast<float>(Angle) == Flaps[D].Angle)
			{
				Edge(Inner, -HalfIn, -Flaps[D].Wide * 0.5);
				Edge(Inner, Flaps[D].Wide * 0.5, HalfIn);
			}
			else
			{
				Edge(Inner, -HalfIn, HalfIn);
			}
		}
	}

	// The stairs: from the ground lane by lane up to each deck
	for (int32 D = 0; D < 3; ++D)
	{
		const float Low = D == 0 ? Ground : Decks[D - 1], High = Decks[D], Half = (Low + High) * 0.5f;
		auto Climb = [&](float X, float From, float To, float FromZ, float ToZ)
		{
			const FVector A(X, From, FromZ), B(X, To, ToZ);
			const FRotator Rot = FRotationMatrix::MakeFromXY(B - A, FVector::ForwardVector * (To > From ? -1.0 : 1.0)).Rotator();
			const FVector Up = FRotationMatrix(Rot).GetUnitAxis(EAxis::Z);
			Floor((A + B) * 0.5 - Up * 5.0, FVector(FVector::Dist(A, B) * 0.5 + 4.0, 50.0, 5.0), Rot);
		};
		Climb((LaneIn + LaneMid) * 0.5f, -Turn, Turn, Low, Half);
		Climb((LaneMid + LaneOut) * 0.5f, Turn, -Turn, Half, High);
		Floor(FVector((LaneIn + LaneOut) * 0.5, (Turn + End) * 0.5, Half - 5.0), FVector((LaneOut - LaneIn) * 0.5, (End - Turn) * 0.5, 5.0), FRotator::ZeroRotator);
		Floor(FVector((LaneIn + LaneOut) * 0.5, -(Turn + End) * 0.5, High - 5.0), FVector((LaneOut - LaneIn) * 0.5, (End - Turn) * 0.5, 5.0), FRotator::ZeroRotator);
		// rails round the landings
		Wall(FVector2D(LaneIn, End), FVector2D(LaneOut, End), Half, Half + Rail);
		Wall(FVector2D(LaneIn, -End), FVector2D(LaneOut, -End), High, High + Rail);
	}
	const float Roof = Decks[2] + Rail;
	Wall(FVector2D(LaneOut, -Turn), FVector2D(LaneOut, End), Ground, Roof);
	Wall(FVector2D(LaneOut, -End), FVector2D(LaneOut, -Turn), Decks[0], Roof); // the way in from the ground is open below
	Wall(FVector2D(LaneMid, -Turn), FVector2D(LaneMid, Turn), Ground, Roof);
	Wall(FVector2D(LaneIn, -Turn), FVector2D(LaneIn, End), Ground, Roof);
	Wall(FVector2D(LaneIn, -Turn), FVector2D(LaneMid, -Turn), Decks[2], Roof); // no flight goes on from the top

	static const TCHAR* const FlapModels[] = { TEXT("SM_RocketFlap_1"), TEXT("SM_RocketFlap_2"), TEXT("SM_RocketFlap_3") };
	for (int32 D = 0; D < 3; ++D)
	{
		const FFlap& F = Flaps[D];
		UStaticMeshComponent* Flap = Mesh(FString::Printf(TEXT("ScafFlap_%d"), D), Model(FlapModels[D]));
		Flap->SetRelativeLocationAndRotation(FRotator(0.f, F.Angle, 0.f).Vector() * Inner + FVector(0.f, 0.f, Decks[D]), FRotator(0.f, F.Angle + 180.f, 0.f));
		ScaffoldFlaps.Add(Flap);
		FlapBoxes.Add(Box(FString::Printf(TEXT("FlapFloor_%d"), D), Flap, FVector(F.Long * 0.5f, 0.f, -5.f), FVector(F.Long * 0.5f, F.Wide * 0.5f, 5.f), FRotator::ZeroRotator, true));
		for (const float Side : { -1.f, 1.f })
		{
			FlapBoxes.Add(Box(FString::Printf(TEXT("FlapRail_%d_%d"), D, Side > 0.f ? 1 : 0), Flap, FVector(F.Long * 0.5f, Side * F.Wide * 0.5f, Rail * 0.5f),
				FVector(F.Long * 0.5f, 3.f, Rail * 0.5f), FRotator::ZeroRotator, false));
		}
	}
	// Deck 3's plank ends before the nose with nothing under it: a rail at its end, the part is fitted over it
	const FFlap& Last = Flaps[2];
	FlapBoxes.Add(Box(TEXT("FlapEnd_2"), ScaffoldFlaps[2], FVector(Last.Long, 0.f, Rail * 0.5f), FVector(3.f, Last.Wide * 0.5f, Rail * 0.5f), FRotator::ZeroRotator, false));
	const FFlap& Middle = Flaps[1];
	FlapBoxes.Add(Box(TEXT("FlapEnd_1"), ScaffoldFlaps[1], FVector(Middle.Long, 0.f, Rail * 0.5f), FVector(3.f, Middle.Wide * 0.5f, Rail * 0.5f), FRotator::ZeroRotator, false));
}

void ARocketSiteBase::UpdateFlaps(float DeltaSeconds)
{
	using namespace RocketScaffold;
	const bool bUp = bHasLaunched || (bLaunchCountdownActive && LaunchCountdownRemaining < FoldBefore);
	const float Goal = bUp ? 1.f : 0.f;
	if (FMath::IsNearlyEqual(FlapUp, Goal))
	{
		return;
	}
	const float Before = FlapUp;
	FlapUp = FMath::FInterpConstantTo(FlapUp, Goal, DeltaSeconds, 1.f / FoldTime);
	for (int32 D = 0; D < ScaffoldFlaps.Num(); ++D)
	{
		FRotator Rot(0.f, Flaps[D].Angle + 180.f, 0.f);
		Rot.Pitch = FoldAngle * FMath::InterpEaseInOut(0.f, 1.f, FlapUp, 1.8f);
		ScaffoldFlaps[D]->SetRelativeRotation(Rot);
	}
	// nobody is thrown by a plank that moves: it is solid only while it lies
	const ECollisionEnabled::Type Solid = FlapUp <= 0.f ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
	for (UBoxComponent* Part : FlapBoxes)
	{
		if (Part->GetCollisionEnabled() != Solid)
		{
			Part->SetCollisionEnabled(Solid);
		}
	}
	if (bUp && Before <= 0.f)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, ScaffoldFlaps[0]->GetComponentLocation(), 1.f, 0.7f);
	}
	else if (FlapUp >= 1.f || FlapUp <= 0.f)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, ScaffoldFlaps[0]->GetComponentLocation(), 1.f, 0.8f);
	}
}

bool ARocketSiteBase::IsOnScaffold(const FVector& Local)
{
	using namespace RocketScaffold;
	return Local.Z > Ground - 15.0 && Local.Z < 1000.0
		&& (Local.SizeSquared2D() < FMath::Square(505.0) || (Local.X > 0.0 && Local.X < LaneOut + 20.0 && FMath::Abs(Local.Y) < End + 20.0));
}
