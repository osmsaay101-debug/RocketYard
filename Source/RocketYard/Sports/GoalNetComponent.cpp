#include "Sports/GoalNetComponent.h"

#include "Components/CapsuleComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/Float16Color.h"
#include "Props/SportsBall.h"
#include "Sports/FootballScoreboard.h"
#include "UObject/ConstructorHelpers.h"

namespace GoalNetLocal
{
	/** split_goal_net_g192.py */
	constexpr int32 TextureX = 48, TextureY = 24;
	struct FSheet
	{
		int32 First, Across, Down, Column;
	};
	/** Top and back, left side, right side */
	constexpr FSheet Sheets[] = { { 0, 29, 23, 0 }, { 667, 8, 20, 30 }, { 827, 8, 20, 39 } };
	constexpr int32 KnotCount = 987;
	const int32 Raw[KnotCount][4] = {
#include "Sports/GoalNetNodes.inl"
	};

	/** The walls of the goal as the ball feels them: a point on it and its direction to the outside. Sag: so much further in the net hangs for a ball that lies on it */
	struct FWall
	{
		FVector At, Out;
		double Sag;
	};
	const TArray<FWall>& GetWalls()
	{
		static const TArray<FWall> Walls = []
		{
			auto Slope = [](double Y0, double Z0, double Y1, double Z1, double Sag) { return FWall{ FVector(0.0, Y0, Z0), FVector(0.0, Z1 - Z0, Y0 - Y1).GetSafeNormal(), Sag }; };
			return TArray<FWall>{ { FVector(-175.0, 0.0, 0.0), FVector(-1.0, 0.0, 0.0), 0.0 }, { FVector(175.0, 0.0, 0.0), FVector(1.0, 0.0, 0.0), 0.0 },
				Slope(-3.4, 224.0, -57.0, 219.0, 12.0), Slope(-57.0, 219.0, -71.0, 205.0, 6.0), Slope(-71.0, 205.0, -101.5, 0.0, 2.0) };
		}();
		return Walls;
	}

	struct FCord
	{
		int32 A, B;
		double Length;
	};
	struct FNet
	{
		TArray<FVector> Knots;
		/** To the outside */
		TArray<FVector> Out;
		TArray<bool> Tied;
		TArray<FCord> CordList;
		/** Left, right, above, below; itself at an edge */
		TArray<FIntVector4> Next;
	};
	const FNet& GetNet()
	{
		static const FNet Net = []
		{
			FNet N;
			for (const int32(&K)[4] : Raw)
			{
				N.Knots.Add(FVector(K[0], K[1], K[2]) * 0.01);
				N.Tied.Add(K[3] != 0);
			}
			for (int32 s = 0; s < 3; ++s)
			{
				const FSheet& S = Sheets[s];
				for (int32 j = 0; j < S.Down; ++j)
				{
					for (int32 i = 0; i < S.Across; ++i)
					{
						const int32 Me = S.First + j * S.Across + i;
						const FIntVector4 Next(i > 0 ? Me - 1 : Me, i < S.Across - 1 ? Me + 1 : Me, j > 0 ? Me - S.Across : Me, j < S.Down - 1 ? Me + S.Across : Me);
						N.Next.Add(Next);
						for (const int32 Other : { Next.Y, Next.W })
						{
							if (Other != Me)
							{
								N.CordList.Add({ Me, Other, FVector::Dist(N.Knots[Me], N.Knots[Other]) });
							}
						}
						FVector Out(s == 1 ? -1.0 : 1.0, 0.0, 0.0);
						if (s == 0)
						{
							const FVector Down = N.Knots[Next.W] - N.Knots[Next.Z];
							Out = FVector(0.0, Down.Z, -Down.Y).GetSafeNormal();
						}
						N.Out.Add(Out);
					}
				}
			}
			return N;
		}();
		return Net;
	}

	/** How far outside the walls it is, below 0 = inside; OutWall: which one is nearest */
	double GetOut(const FVector& P, int32* OutWall = nullptr)
	{
		double Most = -MAX_dbl;
		const TArray<FWall>& Walls = GetWalls();
		for (int32 i = 0; i < Walls.Num(); ++i)
		{
			const double Out = (P - Walls[i].At) | Walls[i].Out;
			if (Out > Most)
			{
				Most = Out;
				if (OutWall)
				{
					*OutWall = i;
				}
			}
		}
		return Most;
	}

	/** 0..1, how far the net gives way there: little where it is tied to the bar, the stays or the ground */
	double GetSlack(int32 Wall, const FVector& P)
	{
		const double Edge = Wall < 2 ? FMath::Min(P.Z, -P.Y) : FMath::Min(175.0 - FMath::Abs(P.X), Wall == 4 ? P.Z : -P.Y);
		return FMath::Clamp(Edge / 70.0, 0.3, 1.0);
	}

	/** Further away nothing is looked at (cm) */
	constexpr double Near = 700.0;
	/** A cord gives so much (part of its length) */
	constexpr double Stretch = 1.03;
	constexpr double MaxKnotSpeed = 650.0;
	constexpr double MaxKnotWay = 70.0;
	constexpr double SubStep = 1.0 / 120.0;
}

UGoalNetComponent::UGoalNetComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork; // the balls and the bodies are where they are drawn

	static ConstructorHelpers::FObjectFinder<UStaticMesh> NetMesh(TEXT("/Game/Art/DormIsland/SM_Dorm_GoalNet.SM_Dorm_GoalNet"));
	SetStaticMesh(NetMesh.Object);
	SetMobility(EComponentMobility::Movable);
	SetUsingAbsoluteLocation(true);
	SetUsingAbsoluteRotation(true);
	SetUsingAbsoluteScale(true);
	SetCanEverAffectNavigation(false);
	SetGenerateOverlapEvents(false);
	SetCollisionEnabled(ECollisionEnabled::NoCollision); // until it hangs
	SetBoundsScale(1.35f);
	bAffectDistanceFieldLighting = false;
	bEvaluateWorldPositionOffset = false;
	SetVisibility(false);
}

void UGoalNetComponent::Hang(const FTransform& Goal)
{
	SetWorldTransform(Goal);
	SetVisibility(true);
	SetCollisionProfileName(TEXT("BlockAll"));
	// One sees and reaches through it, and the balls feel Catch instead of a wall
	SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Ignore);
}

float UGoalNetComponent::GetBulge() const
{
	double Most = 0.0;
	for (int32 i = 0; i < Knots.Num(); ++i)
	{
		Most = FMath::Max(Most, FVector::DistSquared(Knots[i], GoalNetLocal::GetNet().Knots[i]));
	}
	return static_cast<float>(FMath::Sqrt(Most));
}

void UGoalNetComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!IsVisible() || !GetWorld()->IsGameWorld() || DeltaTime <= 0.f)
	{
		return;
	}

	Balls.RemoveAllSwap([](const FBall& B) { return !B.Ball.IsValid(); });
	for (TActorIterator<ASportsBall> It(GetWorld()); It; ++It)
	{
		FBall* Known = Balls.FindByPredicate([&It](const FBall& B) { return B.Ball == *It; });
		if (It->GetHolder() || FVector::DistSquared(It->GetActorLocation(), GetComponentLocation()) > FMath::Square(GoalNetLocal::Near))
		{
			if (Known)
			{
				Known->Side = ESide::Unknown;
			}
			continue;
		}
		if (!Known)
		{
			Known = &Balls.AddDefaulted_GetRef();
			Known->Ball = *It;
		}
		Watch(*Known, DeltaTime);
		Catch(*Known, DeltaTime);
	}

	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	TArray<FPress> Presses;
	FindPresses(Presses);
	for (FBall& B : Balls)
	{
		if (B.Ball.IsValid())
		{
			B.Last = GetComponentTransform().InverseTransformPosition(B.Ball->GetActorLocation());
		}
	}
	if (!bMoves && Presses.ContainsByPredicate([this](const FPress& P) { return Touches(P); }))
	{
		bMoves = true;
		Knots = GoalNetLocal::GetNet().Knots;
		Speeds.Init(FVector::ZeroVector, Knots.Num());
		SetEvaluateWorldPositionOffset(true);
	}
	if (bMoves)
	{
		Move(FMath::Min(DeltaTime, 0.05f), Presses);
		Draw();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The ball in the net

void UGoalNetComponent::Watch(FBall& Ball, float DeltaTime)
{
	const FVector Here = GetComponentTransform().InverseTransformPosition(Ball.Ball->GetActorLocation());
	if (Ball.Side == ESide::Unknown || FVector::DistSquared(Ball.Last, Here) > FMath::Square(4500.0 * DeltaTime + 100.0)) // it was put there
	{
		Ball.Side = Here.Y > 0.0 ? ESide::Front : GoalNetLocal::GetOut(Here) < 0.0 ? ESide::Inside : ESide::Outside;
		Ball.Wall = INDEX_NONE;
		Ball.Last = Here;
	}
	else if (Here.Y > 0.0)
	{
		Ball.Side = ESide::Front;
		Ball.Wall = INDEX_NONE;
	}
	else if (Ball.Side == ESide::Front)
	{
		// Where it went over the line says on which side of the net it is, however far it has come since
		const FVector Over = Ball.Last.Y > 0.0 ? FMath::Lerp(Ball.Last, Here, Ball.Last.Y / (Ball.Last.Y - Here.Y)) : Here;
		Ball.Side = GoalNetLocal::GetOut(Over) < 0.0 ? ESide::Inside : ESide::Outside;
	}
}

void UGoalNetComponent::Catch(FBall& Ball, float DeltaTime)
{
	if (Ball.Side != ESide::Inside && Ball.Side != ESide::Outside)
	{
		return;
	}
	const TArray<GoalNetLocal::FWall>& Walls = GoalNetLocal::GetWalls();
	const FTransform& Goal = GetComponentTransform();
	ASportsBall* It = Ball.Ball.Get();
	const bool bServer = GetNetMode() != NM_Client;
	const bool bInside = Ball.Side == ESide::Inside;
	const double Radius = It->BallRadius;
	const FVector Was = Goal.InverseTransformPosition(It->GetActorLocation());
	const FVector WasSpeed = Goal.InverseTransformVectorNoScale(It->GetVelocity());
	FVector Here = Was, Speed = WasSpeed;

	int32 Nearest = Ball.Wall;
	if (!bInside && Nearest == INDEX_NONE)
	{
		GoalNetLocal::GetOut(Here, &Nearest);
	}
	bool bIn = false;
	for (int32 i = 0; i < Walls.Num(); ++i)
	{
		if (!bInside && i != Nearest)
		{
			continue; // from outside it leans on one wall
		}
		const FVector Way = bInside ? Walls[i].Out : -Walls[i].Out; // into the net
		const double Deep = ((Here - Walls[i].At) | Way) + Radius - (bInside ? 0.0 : Walls[i].Sag);
		double Into = Speed | Way;
		const FVector Along = Speed - Way * Into;
		const double Slack = GoalNetLocal::GetSlack(i, Here), Give = MaxGive * Slack;
		if (Deep > Give + 4.0)
		{
			Here -= Way * (Deep - Give);
		}
		if (Deep > 0.0)
		{
			bIn = true;
			const double Hold = Firmness / Slack * (1.0 + FMath::Square(Deep / (25.0 * Slack)));
			const double Held = (Into - Hold * Deep * DeltaTime) / (1.0 + 3.0 * DeltaTime + Hold * DeltaTime * DeltaTime);
			Into = FMath::Max(Held, FMath::Min(Into, -static_cast<double>(GiveBack)));
		}
		Into = FMath::Min(Into, FMath::Max(0.0, Give - Deep) / DeltaTime);
		// The cords round it brake it along the net as well
		Speed = Way * Into + Along * (Deep > 0.0 ? FMath::Exp(-7.0 * DeltaTime * FMath::Min(1.0, Deep / 12.0)) : 1.0);
	}
	Ball.Wall = !bInside && bIn ? Nearest : INDEX_NONE;

	if (!Here.Equals(Was, 0.01))
	{
		It->SetActorLocation(Goal.TransformPosition(Here), false, nullptr, ETeleportType::TeleportPhysics); // on a client it had run ahead of the server's
	}
	if (bServer && !Speed.Equals(WasSpeed, 0.5))
	{
		It->HoldInNet(Goal.TransformVectorNoScale(Speed));
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The cords

void UGoalNetComponent::FindPresses(TArray<FPress>& Out)
{
	const FTransform& Goal = GetComponentTransform();
	for (const FBall& B : Balls)
	{
		if (B.Ball.IsValid() && (B.Side == ESide::Inside || B.Side == ESide::Outside))
		{
			Out.Add({ B.Last, Goal.InverseTransformPosition(B.Ball->GetActorLocation()), 0.0, B.Ball->BallRadius + 1.0, B.Side == ESide::Inside });
		}
	}
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const UCapsuleComponent* Body = It->GetCapsuleComponent();
		if (!Body || !Body->IsQueryCollisionEnabled() || FVector::DistSquared(Body->GetComponentLocation(), Goal.GetLocation()) > FMath::Square(400.0))
		{
			continue;
		}
		const FVector Here = Goal.InverseTransformPosition(Body->GetComponentLocation());
		if (Here.Y < 0.0 && GoalNetLocal::GetOut(Here) < 0.0)
		{
			Out.Add({ Here, Here, Body->GetScaledCapsuleHalfHeight_WithoutHemisphere(), Body->GetScaledCapsuleRadius(), true });
		}
	}
}

bool UGoalNetComponent::Touches(const FPress& Press) const
{
	const GoalNetLocal::FNet& Net = GoalNetLocal::GetNet();
	for (int32 i = 0; i < Net.Knots.Num(); ++i)
	{
		FVector From = Net.Knots[i] - Press.To;
		From.Z -= FMath::Clamp(From.Z, -Press.HalfHeight, Press.HalfHeight);
		if (!Net.Tied[i] && From.SizeSquared() < FMath::Square(Press.Radius - 0.5))
		{
			return true;
		}
	}
	// A hard shot may already be behind the cords
	return Press.HalfHeight == 0.0 && (GoalNetLocal::GetOut(Press.To) > 0.0) == Press.bInside;
}

void UGoalNetComponent::Press(const FPress& Press, double Part)
{
	const GoalNetLocal::FNet& Net = GoalNetLocal::GetNet();
	const FVector Middle = FMath::Lerp(Press.From, Press.To, Part);
	for (int32 i = 0; i < Knots.Num(); ++i)
	{
		if (Net.Tied[i])
		{
			continue;
		}
		FVector From = Knots[i] - Middle;
		From.Z -= FMath::Clamp(From.Z, -Press.HalfHeight, Press.HalfHeight);
		const FVector Way = Press.bInside ? Net.Out[i] : -Net.Out[i];
		const double High = From | Way;
		const double Beside = From.SizeSquared() - High * High;
		if (Beside < FMath::Square(Press.Radius) && High > -Press.Radius - MaxGive)
		{
			const double Needed = FMath::Sqrt(FMath::Square(Press.Radius) - Beside);
			if (High < Needed)
			{
				Knots[i] += Way * (Needed - High); // always to the side the net hangs on, so nothing slips through
			}
		}
	}
}

void UGoalNetComponent::Move(float DeltaTime, const TArray<FPress>& Presses)
{
	using namespace GoalNetLocal;
	const FNet& Net = GetNet();
	const int32 Steps = FMath::Max(1, FMath::CeilToInt32(DeltaTime / SubStep));
	const double Dt = DeltaTime / Steps;
	const double Keep = FMath::Exp(-Calm * Dt);
	TArray<FVector> Before, Off;
	Off.SetNumUninitialized(Knots.Num());
	double Fastest = 0.0;
	for (int32 Step = 0; Step < Steps; ++Step)
	{
		Before = Knots;
		for (int32 i = 0; i < Knots.Num(); ++i)
		{
			Off[i] = Knots[i] - Net.Knots[i];
		}
		for (int32 i = 0; i < Knots.Num(); ++i)
		{
			if (!Net.Tied[i])
			{
				const FIntVector4& N = Net.Next[i];
				const FVector Pull = (Off[N.X] + Off[N.Y] + Off[N.Z] + Off[N.W]) * 0.25 - Off[i];
				Speeds[i] = (Speeds[i] + (Pull * Ripple - Off[i] * SwingBack) * Dt) * Keep;
				Knots[i] += Speeds[i] * Dt;
			}
		}
		for (int32 Turn = 0; Turn < 4; ++Turn)
		{
			for (const FCord& T : Net.CordList)
			{
				const double WeightA = Net.Tied[T.A] ? 0.0 : 1.0, WeightB = Net.Tied[T.B] ? 0.0 : 1.0;
				const FVector Way = Knots[T.B] - Knots[T.A];
				const double Longest = T.Length * Stretch, Square = Way.SizeSquared();
				if (Square > Longest * Longest && WeightA + WeightB > 0.0)
				{
					const double Length = FMath::Sqrt(Square);
					const FVector Pull = Way * ((Length - Longest) / Length / (WeightA + WeightB));
					Knots[T.A] += Pull * WeightA;
					Knots[T.B] -= Pull * WeightB;
				}
			}
			for (const FPress& P : Presses)
			{
				Press(P, static_cast<double>(Step + 1) / Steps);
			}
		}
		for (int32 i = 0; i < Knots.Num(); ++i)
		{
			if (!Net.Tied[i])
			{
				Knots[i] = Net.Knots[i] + (Knots[i] - Net.Knots[i]).GetClampedToMaxSize(MaxKnotWay);
				Knots[i].Z = FMath::Max(Knots[i].Z, 1.0);
				Speeds[i] = ((Knots[i] - Before[i]) / Dt).GetClampedToMaxSize(MaxKnotSpeed);
				Fastest = FMath::Max(Fastest, Speeds[i].SizeSquared());
			}
		}
	}
	if (Fastest < 4.0 && GetBulge() < 0.25f)
	{
		Rest();
	}
}

void UGoalNetComponent::Rest()
{
	bMoves = false;
	Knots = GoalNetLocal::GetNet().Knots;
	SetEvaluateWorldPositionOffset(false);
}

void UGoalNetComponent::Draw()
{
	using namespace GoalNetLocal;
	if (!Cords)
	{
		Cords = CreateDynamicMaterialInstance(0);
		for (int32 i = 0; i < 2; ++i)
		{
			UTexture2D* New = UTexture2D::CreateTransient(TextureX, TextureY, PF_FloatRGBA);
			if (!New)
			{
				return;
			}
			New->SRGB = false;
			New->Filter = TF_Bilinear;
			New->AddressX = New->AddressY = TA_Clamp;
			New->LODGroup = TEXTUREGROUP_Pixels2D;
			New->CompressionSettings = TC_HDR;
			if (FTexture2DMipMap* Mip = New->GetPlatformData() ? &New->GetPlatformData()->Mips[0] : nullptr)
			{
				FMemory::Memzero(Mip->BulkData.Lock(LOCK_READ_WRITE), TextureX * TextureY * sizeof(FFloat16Color));
				Mip->BulkData.Unlock();
			}
			New->UpdateResource();
			Ways.Add(New);
		}
	}
	if (!Cords || Ways.Num() < 2)
	{
		return;
	}
	const FNet& Net = GetNet();
	FFloat16Color* Pixels = new FFloat16Color[TextureX * TextureY];
	FMemory::Memzero(Pixels, TextureX * TextureY * sizeof(FFloat16Color));
	for (const FSheet& S : Sheets)
	{
		for (int32 j = 0; j < S.Down; ++j)
		{
			for (int32 i = 0; i < S.Across; ++i)
			{
				const int32 Knot = S.First + j * S.Across + i;
				const FVector Off = Knots[Knot] - Net.Knots[Knot];
				Pixels[j * TextureX + S.Column + i] = FFloat16Color(FLinearColor(static_cast<float>(Off.X), static_cast<float>(Off.Y), static_cast<float>(Off.Z), 1.f));
			}
		}
	}
	const int32 Old = Shown;
	Shown = 1 - Shown;
	FUpdateTextureRegion2D* Region = new FUpdateTextureRegion2D(0, 0, 0, 0, TextureX, TextureY);
	Ways[Shown]->UpdateTextureRegions(0, 1, Region, TextureX * sizeof(FFloat16Color), sizeof(FFloat16Color), reinterpret_cast<uint8*>(Pixels), [](uint8* Data, const FUpdateTextureRegion2D* Regions)
	{
		delete[] reinterpret_cast<FFloat16Color*>(Data);
		delete Regions;
	});
	Cords->SetTextureParameterValue(TEXT("Ways"), Ways[Shown]);
	Cords->SetTextureParameterValue(TEXT("WaysBefore"), Ways[Old]);
}
