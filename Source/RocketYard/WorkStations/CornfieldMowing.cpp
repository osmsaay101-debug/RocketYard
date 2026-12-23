// G-85: the sickle in the cornfield (ADenseCornfieldManager): what is cut, how it falls, how it grows again
#include "WorkStations/FarmCropPlot.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Sickle.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "WorkStations/CaveOddity.h"

namespace RYMowing
{
	constexpr int32 MostToppled = 96;   // on the ground at once; the oldest makes room
	constexpr int32 MostCobs = 24;
	constexpr float FallSeconds = 0.62f;
	constexpr float SinkSeconds = 1.4f;
	constexpr float CobSeconds = 0.5f;
	constexpr double CutHeight = 14.0;  // of the stubble
	constexpr float GrowSeconds = 3.5f;

	const FTransform Nowhere(FQuat::Identity, FVector(0.0, 0.0, -100000.0), FVector(0.001));

	/** What one swing reaches */
	/** A place holds five stalks; the outer ones stand this far (cm) from its middle */
	constexpr float ClusterWide = 50.f;

	struct FSweep
	{
		FVector Feet, Ahead;
		double Reach, CosHalf;

		FSweep(const ACH_Prisoner& Who, float InReach, float HalfAngle)
			: Feet(Who.GetActorLocation() - FVector(0.0, 0.0, 92.0))
			, Ahead(FRotator(0.f, Who.GetActorRotation().Yaw, 0.f).Vector())
			, Reach(InReach)
			, CosHalf(FMath::Cos(FMath::DegreesToRadians(HalfAngle)))
		{
		}

		/** Wide: how far the corn spreads round this point; one touched stalk brings all of it down */
		bool Meets(const FVector& At, double Wide = 0.0) const
		{
			const FVector Off = At - Feet;
			const double Far = Off.Size2D();
			if (Far >= Reach + Wide || FMath::Abs(Off.Z) >= 170.0)
			{
				return false;
			}
			// He stands in the middle of the corn: what is round his feet comes down as well
			return Far < 45.0 + Wide || (Off.GetSafeNormal2D() | Ahead) > FMath::Cos(FMath::Min(UE_DOUBLE_PI, FMath::Acos(CosHalf) + FMath::Asin(Wide / Far)));
		}
	};

	FTransform Sized(const FTransform& Stands, const FVector& Shape)
	{
		FTransform T = Stands;
		T.SetScale3D(Stands.GetScale3D() * Shape);
		return T;
	}
}

float CornGrowth(float Seconds)
{
	return FMath::InterpEaseOut(0.06f, 1.f, FMath::Clamp(Seconds / RYMowing::GrowSeconds, 0.f, 1.f), 2.f);
}

FVector CornShape(float Size)
{
	const double Wide = FMath::Lerp(0.45, 1.0, static_cast<double>(Size));
	return FVector(Wide, Wide, Size);
}

template <typename F>
void ADenseCornfieldManager::EachPlaceNear(const FVector& At, float Reach, F Do) const
{
	if (PlacesAcross <= 0)
	{
		return;
	}
	// The corn stands up to 0.28 of a step beside its place
	const double Step = FMath::Max(90.f, StalkSpacing);
	const FVector Corner = GetActorLocation() - FVector(HalfExtentX, HalfExtentY, 0.0);
	auto Range = [&](double Along, int32 Most, int32& From, int32& To)
	{
		From = FMath::Clamp(FMath::FloorToInt32((Along - Reach) / Step - 0.3), 0, Most - 1);
		To = FMath::Clamp(FMath::CeilToInt32((Along + Reach) / Step + 0.3), 0, Most - 1);
	};
	int32 X0, X1, Y0, Y1;
	Range(At.X - Corner.X, Places.Num() / PlacesAcross, X0, X1);
	Range(At.Y - Corner.Y, PlacesAcross, Y0, Y1);
	for (int32 x = X0; x <= X1; ++x)
	{
		for (int32 y = Y0; y <= Y1; ++y)
		{
			const int32 Place = x * PlacesAcross + y;
			if (Places[Place].Corn != INDEX_NONE)
			{
				Do(Place);
			}
		}
	}
}

// =====================================================================================================================
// Server
// =====================================================================================================================

int32 ADenseCornfieldManager::CutCorn(ACH_Prisoner* Who, float Reach, float HalfAngle, int32& Ripe, FVector& Middle)
{
	Ripe = 0;
	Middle = FVector::ZeroVector;
	if (!HasAuthority() || !Who || CornIsCut.Num() * 32 < Places.Num() || !GetWorld())
	{
		return 0;
	}
	const RYMowing::FSweep Sweep(*Who, Reach, HalfAngle);
	const double Again = GetWorld()->GetTimeSeconds() + MownRegrowSeconds;
	int32 Fell = 0;
	EachPlaceNear(Sweep.Feet, Reach + RYMowing::ClusterWide, [&](int32 Place)
	{
		const FVector At = Places[Place].Stands.GetLocation();
		if (!IsCut(Place) && Sweep.Meets(At, RYMowing::ClusterWide))
		{
			CornIsCut[Place / 32] |= 1u << (Place % 32);
			Mown.Emplace(Place, Again + FMath::FRandRange(0.f, 8.f));
			Middle += At;
			++Fell;
		}
	});
	const bool bPlain = Fell > 0;
	for (TActorIterator<ACornStalkHarvestActor> It(GetWorld()); It; ++It)
	{
		if (!It->IsMown() && Sweep.Meets(It->GetActorLocation()))
		{
			Ripe += It->MowDown() ? 1 : 0;
			Middle += It->GetActorLocation();
			++Fell;
		}
	}
	if (Fell > 0)
	{
		Middle /= Fell;
	}
	if (bPlain)
	{
		ShowCutCorn(false);
		ForceNetUpdate();
	}
	return Fell;
}

void ADenseCornfieldManager::RegrowServer(double Now)
{
	if (Now < NextRegrowLook || Mown.Num() == 0)
	{
		return;
	}
	NextRegrowLook = Now + 0.5;
	bool bAny = false;
	for (int32 i = Mown.Num() - 1; i >= 0; --i)
	{
		if (Now < Mown[i].Value)
		{
			continue;
		}
		const int32 Place = Mown[i].Key;
		const FVector At = Places[Place].Stands.GetLocation();
		bool bInTheWay = false;
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It && !bInTheWay; ++It)
		{
			bInTheWay = FVector::DistSquared2D(It->GetActorLocation(), At) < FMath::Square(260.0);
		}
		if (bInTheWay)
		{
			Mown[i].Value = Now + 4.0;
			continue;
		}
		CornIsCut[Place / 32] &= ~(1u << (Place % 32));
		Mown.RemoveAtSwap(i);
		bAny = true;
	}
	if (bAny)
	{
		ShowCutCorn(false);
		ForceNetUpdate();
	}
}

// =====================================================================================================================
// Every machine, looks only
// =====================================================================================================================

bool ADenseCornfieldManager::IsCornAhead(const ACH_Prisoner* Who, float Reach, float HalfAngle) const
{
	if (!Who || !GetWorld())
	{
		return false;
	}
	const RYMowing::FSweep Sweep(*Who, Reach, HalfAngle);
	bool bAny = false;
	EachPlaceNear(Sweep.Feet, Reach + RYMowing::ClusterWide, [&](int32 Place)
	{
		bAny |= !IsCut(Place) && Sweep.Meets(Places[Place].Stands.GetLocation(), RYMowing::ClusterWide);
	});
	for (TActorIterator<ACornStalkHarvestActor> It(GetWorld()); It && !bAny; ++It)
	{
		bAny = !It->IsMown() && Sweep.Meets(It->GetActorLocation());
	}
	return bAny;
}

void ADenseCornfieldManager::OnRep_CutCorn()
{
	if (bBuiltInstances)
	{
		ShowCutCorn(false);
	}
}

void ADenseCornfieldManager::ShowCutCorn(bool bAtOnce)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	for (int32 i = 0; i < Places.Num(); ++i)
	{
		FCornPlace& Place = Places[i];
		const bool bCut = IsCut(i);
		if (Place.Corn == INDEX_NONE || Place.bShownCut == bCut)
		{
			continue;
		}
		Place.bShownCut = bCut;
		if (!bCut)
		{
			Place.Growing = 0.f;
			GrowingPlaces.Add(i);
			continue;
		}
		if (Place.Growing >= 0.f)
		{
			Place.Growing = -1.f;
			GrowingPlaces.RemoveSwap(i);
		}
		DenseCornISM->UpdateInstanceTransform(Place.Corn, RYMowing::Nowhere, true, true, true);
		if (Place.Stubble == INDEX_NONE)
		{
			if (FreeStubble.Num() > 0)
			{
				Place.Stubble = FreeStubble.Pop();
				StubbleISM->UpdateInstanceTransform(Place.Stubble, Place.Stands, true, true, true);
			}
			else
			{
				Place.Stubble = StubbleISM->AddInstance(Place.Stands, true);
			}
		}
		if (!bAtOnce)
		{
			Topple(Place.Stands);
		}
	}
}

bool ADenseCornfieldManager::FindSickle(const FVector& At, FVector& Way, float& After) const
{
	const ACH_Prisoner* Who = nullptr;
	double Best = FMath::Square(340.0);
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const double Far = FVector::DistSquared2D(It->GetActorLocation(), At);
		if (Far < Best && It->GetEquippedToolSlot() == UCOMP_Sickle::ToolSlot)
		{
			Best = Far;
			Who = *It;
		}
	}
	if (!Who)
	{
		return false;
	}
	// The blade comes from his right: it takes the corn with it to the left, and away from him
	const FVector Off = At - Who->GetActorLocation();
	const FVector Right = Who->GetActorRightVector();
	const double Aside = FMath::RadiansToDegrees(FMath::Atan2(Off | Right, FMath::Max(1.0, Off | Who->GetActorForwardVector())));
	After = static_cast<float>(FMath::Clamp((65.0 - Aside) / 130.0, 0.0, 1.0)) * 0.13f;
	Way = (Right * -0.9 + Off.GetSafeNormal2D() * 0.55).GetSafeNormal2D();
	return true;
}

void ADenseCornfieldManager::MakeMowingPools()
{
	Toppled.Reset();
	FlyingCobs.Reset();
	FreeStubble.Reset();
	GrowingPlaces.Reset();
	NextToppled = 0;
	auto Hide = [](UInstancedStaticMeshComponent* C, int32 Count)
	{
		TArray<FTransform> Hidden;
		Hidden.Init(RYMowing::Nowhere, Count);
		C->ClearInstances();
		C->AddInstances(Hidden, false, true);
	};
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	Toppled.SetNum(RYMowing::MostToppled);
	FlyingCobs.SetNum(RYMowing::MostCobs);
	Hide(ToppledISM, Toppled.Num());
	Hide(FlyingCobISM, FlyingCobs.Num());
	constexpr int32 FirstStubble = 64;
	Hide(StubbleISM, FirstStubble);
	for (int32 i = 0; i < FirstStubble; ++i)
	{
		FreeStubble.Add(i);
	}
}

void ADenseCornfieldManager::Topple(const FTransform& Stood)
{
	if (Toppled.Num() == 0)
	{
		return;
	}
	FToppled& One = Toppled[NextToppled];
	NextToppled = (NextToppled + 1) % Toppled.Num();
	float After = 0.f;
	if (!FindSickle(Stood.GetLocation(), One.Way, After))
	{
		One.Way = FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f).Vector();
	}
	One.Way = FRotator(0.f, FMath::FRandRange(-16.f, 16.f), 0.f).RotateVector(One.Way);
	One.Stood = Stood;
	One.Age = -After - 0.001f;
	One.Lies = FMath::FRandRange(6.5f, 9.5f);
	bMowingMoves = true;
}

void ADenseCornfieldManager::PlayCut(const FVector& At, const FVector& Way)
{
	UWorld* World = GetWorld();
	NotifyHarvestPulse(At);
	if (CutEffect)
	{
		if (UNiagaraComponent* Burst = UNiagaraFunctionLibrary::SpawnSystemAtLocation(World, CutEffect, At + FVector(0.0, 0.0, 45.0), FRotator::ZeroRotator, FVector::OneVector, true, true, ENCPoolMethod::AutoRelease))
		{
			Burst->SetVariableVec3(TEXT("Dir"), Way);
			Burst->SetVariableFloat(TEXT("Amount"), 1.f);
		}
	}
	const double Now = World->GetTimeSeconds();
	if (World->IsGameWorld() && Now >= NextCutSound && CutSounds.Num() > 0)
	{
		NextCutSound = Now + 0.07; // the stalks of one swing are heard one after the other
		UGameplayStatics::PlaySoundAtLocation(this, CutSounds[FMath::RandRange(0, CutSounds.Num() - 1)], At + FVector(0.0, 0.0, 40.0), 0.7f, FMath::FRandRange(0.93f, 1.07f), 0.f, CutHearing);
	}
}

void ADenseCornfieldManager::Multicast_CobsFly_Implementation(ACH_Prisoner* To, FVector_NetQuantize From, uint8 Cobs)
{
	if (!To)
	{
		return;
	}
	int32 Left = FMath::Min<int32>(Cobs, 12);
	for (FFlyingCob& One : FlyingCobs)
	{
		if (Left <= 0)
		{
			break;
		}
		if (One.bFlies)
		{
			continue;
		}
		One.To = To;
		One.From = FVector(From) + FVector(FMath::FRandRange(-60.0, 60.0), FMath::FRandRange(-60.0, 60.0), FMath::FRandRange(75.0, 125.0));
		One.Age = -0.12f - 0.07f * Left;
		One.Turn = FMath::FRandRange(0.f, 360.f);
		One.bFlies = true;
		--Left;
	}
}

namespace RYMowing
{
	/** Cut corn at this moment: it slips off its stubble, topples, lies there and sinks away.
	 *  Its own X or Y axis turns into the way it falls, so that it can be pressed flat under its weight. */
	FTransform ToppledAt(const FTransform& Stood, const FVector& Way, float Age, float Lies, double Bottom)
	{
		const float u = FMath::Max(0.f, Age) / FallSeconds;
		const float Down = FMath::Min(1.f, FMath::Pow(u, 2.1f));
		float Angle = 86.f * Down;
		if (u > 1.f && u < 1.5f)
		{
			Angle -= 5.f * FMath::Sin(UE_PI * (u - 1.f) / 0.5f);
		}
		const float Sunk = FMath::SmoothStep(0.f, 1.f, (Age - Lies) / SinkSeconds);

		const float Off = FMath::FindDeltaAngleDegrees(static_cast<float>(Stood.Rotator().Yaw), static_cast<float>(Way.Rotation().Yaw));
		const float Quarter = FMath::RoundToFloat(Off / 90.f);
		const bool bAlongX = FMath::RoundToInt(Quarter) % 2 == 0;
		const FQuat Twist(FVector::UpVector, FMath::DegreesToRadians((Off - Quarter * 90.f) * Down));
		const FQuat Tip(FVector::CrossProduct(FVector::UpVector, Way), FMath::DegreesToRadians(Angle));

		FVector Size = Stood.GetScale3D();
		(bAlongX ? Size.X : Size.Y) *= FMath::Lerp(1.0, 0.40, static_cast<double>(Down)) * (1.0 - 0.5 * Sunk);
		const FQuat Turn = Tip * Twist * Stood.GetRotation();
		// The foot of what falls: on the stubble at first, then beside it on the ground
		const FVector Foot = Stood.GetLocation() - Way * (26.0 * Down) + FVector(0.0, 0.0, CutHeight + 9.0 * Down - 42.0 * Sunk);
		return FTransform(Turn, Foot - Turn.RotateVector(FVector(0.0, 0.0, Bottom * Size.Z)), Size);
	}
}

void ADenseCornfieldManager::TickMowing(float DeltaSeconds)
{
	if (HasAuthority() && GetWorld()->IsGameWorld())
	{
		RegrowServer(GetWorld()->GetTimeSeconds());
	}

	for (int32 k = GrowingPlaces.Num() - 1; k >= 0; --k)
	{
		FCornPlace& Place = Places[GrowingPlaces[k]];
		Place.Growing += DeltaSeconds;
		const float Size = CornGrowth(Place.Growing);
		DenseCornISM->UpdateInstanceTransform(Place.Corn, RYMowing::Sized(Place.Stands, CornShape(Size)), true, true, true);
		if (Size >= 1.f)
		{
			Place.Growing = -1.f;
			if (Place.Stubble != INDEX_NONE)
			{
				StubbleISM->UpdateInstanceTransform(Place.Stubble, RYMowing::Nowhere, true, true, true);
				FreeStubble.Add(Place.Stubble);
				Place.Stubble = INDEX_NONE;
			}
			GrowingPlaces.RemoveAtSwap(k);
		}
	}

	if (bMowingMoves)
	{
		bMowingMoves = false;
		const double Bottom = ToppledISM->GetStaticMesh() ? ToppledISM->GetStaticMesh()->GetBoundingBox().Min.Z : 0.0;
		for (int32 i = 0; i < Toppled.Num(); ++i)
		{
			FToppled& One = Toppled[i];
			if (One.Lies <= 0.f)
			{
				continue;
			}
			bMowingMoves = true;
			const float Before = One.Age;
			One.Age += DeltaSeconds;
			if (Before < 0.f && One.Age >= 0.f)
			{
				PlayCut(One.Stood.GetLocation(), One.Way);
			}
			if (One.Age >= One.Lies + RYMowing::SinkSeconds)
			{
				One.Lies = 0.f;
				ToppledISM->UpdateInstanceTransform(i, RYMowing::Nowhere, true, true, true);
			}
			else if (One.Age < RYMowing::FallSeconds * 1.6f || One.Age > One.Lies)
			{
				ToppledISM->UpdateInstanceTransform(i, RYMowing::ToppledAt(One.Stood, One.Way, One.Age, One.Lies, Bottom), true, true, Before < 0.f);
			}
		}
	}

	for (int32 i = 0; i < FlyingCobs.Num(); ++i)
	{
		FFlyingCob& One = FlyingCobs[i];
		if (!One.bFlies)
		{
			continue;
		}
		One.Age += DeltaSeconds;
		const ACH_Prisoner* To = One.To.Get();
		const ACaveOddity* Basket = ACaveOddity::OnBackOf(To);
		if (!Basket || One.Age >= RYMowing::CobSeconds)
		{
			One.bFlies = false;
			FlyingCobISM->UpdateInstanceTransform(i, RYMowing::Nowhere, true, true, true);
			if (Basket && GetWorld()->IsGameWorld() && CobSounds.Num() > 0)
			{
				UGameplayStatics::PlaySoundAtLocation(this, CobSounds[FMath::RandRange(0, CobSounds.Num() - 1)], To->GetActorLocation() + FVector(0.0, 0.0, 30.0), 0.5f, FMath::FRandRange(0.92f, 1.08f), 0.f, CutHearing);
			}
			continue;
		}
		if (One.Age < 0.f)
		{
			continue;
		}
		// In a bow past his shoulder, never through his eyes
		const double u = One.Age / RYMowing::CobSeconds;
		const FVector End = Basket->BackAt(To, To->IsLocallyControlled() && !To->IsThirdPerson()).GetLocation() + FVector(0.0, 0.0, 20.0);
		const double Bow = FMath::Sin(UE_DOUBLE_PI * u);
		const FVector At = FMath::Lerp(One.From, End, u) + FVector(0.0, 0.0, 60.0 * Bow) + To->GetActorRightVector() * ((i % 2 ? 48.0 : -48.0) * Bow);
		FlyingCobISM->UpdateInstanceTransform(i, FTransform(FRotator(One.Age * 540.f + One.Turn, One.Turn, 0.f), At), true, true, false);
	}
}

// =====================================================================================================================
// Pictures and measurements in the editor
// =====================================================================================================================

FString ADenseCornfieldManager::Debug_Grow(int32 Seed)
{
	UWorld* World = GetWorld();
	if (!World || World->IsGameWorld())
	{
		return FString();
	}
	for (TActorIterator<ACornStalkHarvestActor> It(World); It; ++It)
	{
		It->Destroy();
	}
	for (TActorIterator<AContrabandWeedPickup> It(World); It; ++It)
	{
		It->Destroy();
	}
	FieldSeed = Seed;
	bBuiltInstances = false;
	Mown.Reset();
	BuildCornfieldInstances();
	SpawnInteractiveFieldActorsServer();
	int32 Ripe = 0;
	for (TActorIterator<ACornStalkHarvestActor> It(World); It; ++It)
	{
		Ripe += It->bHasRipeCob ? 1 : 0;
	}
	return FString::Printf(TEXT("%d places, %d with corn, %d ripe stalks, %d words"), Places.Num(), DenseCornISM->GetInstanceCount(), Ripe, CornIsCut.Num());
}

FString ADenseCornfieldManager::Debug_Pass(float Seconds)
{
	if (!GetWorld() || GetWorld()->IsGameWorld())
	{
		return FString();
	}
	const int32 Steps = FMath::Max(1, FMath::RoundToInt(Seconds * 60.f));
	double Cost = 0.0, Worst = 0.0;
	for (int32 i = 0; i < Steps; ++i)
	{
		const double Start = FPlatformTime::Seconds();
		TickMowing(1.f / 60.f);
		const double Took = FPlatformTime::Seconds() - Start;
		Cost += Took;
		Worst = FMath::Max(Worst, Took);
	}
	int32 Lying = 0, Cut = 0;
	for (const FToppled& One : Toppled)
	{
		Lying += One.Lies > 0.f ? 1 : 0;
	}
	for (const FCornPlace& Place : Places)
	{
		Cut += Place.bShownCut ? 1 : 0;
	}
	return FString::Printf(TEXT("%d cut, %d falling or lying, %d stubble, %d growing; %.3f ms a frame, worst %.2f"), Cut, Lying, StubbleISM->GetInstanceCount() - FreeStubble.Num(), GrowingPlaces.Num(), 1000.0 * Cost / Steps, 1000.0 * Worst);
}

FString ADenseCornfieldManager::Debug_PickByHand(int32 Cobs, float WalkSpeed, float Aim) const
{
	TArray<FVector> Ripe;
	for (TActorIterator<ACornStalkHarvestActor> It(GetWorld()); It; ++It)
	{
		if (It->bHasRipeCob)
		{
			Ripe.Add(It->GetActorLocation());
		}
	}
	FVector At = GetActorLocation() - FVector(0.0, HalfExtentY, 0.0);
	constexpr double Arm = 230.0;
	double Seconds = 0.0, Walked = 0.0;
	int32 Got = 0;
	while (Got < Cobs && Ripe.Num() > 0)
	{
		int32 Next = 0;
		for (int32 i = 1; i < Ripe.Num(); ++i)
		{
			Next = FVector::DistSquared2D(Ripe[i], At) < FVector::DistSquared2D(Ripe[Next], At) ? i : Next;
		}
		const double Far = FVector::Dist2D(Ripe[Next], At);
		const double Walk = FMath::Max(0.0, Far - Arm);
		At = FMath::Lerp(At, Ripe[Next], Far > 1.0 ? Walk / Far : 0.0);
		Walked += Got > 0 ? Walk : 0.0; // the clock starts at the first cob
		Seconds += (Got > 0 ? Walk / WalkSpeed : 0.0) + Aim;
		Ripe.RemoveAtSwap(Next);
		++Got;
	}
	return FString::Printf(TEXT("by hand: %d cobs in %.1f s, %.0f m walked"), Got, Seconds, Walked / 100.0);
}
