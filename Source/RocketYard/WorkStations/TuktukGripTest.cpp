// G-174: the fuller the bed of the tuktuk, the better it holds the road; small plants give way to it, rocks, trees and walls do not.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.TuktukGrip; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/Paths.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/TuktukRules.h"
#include "WorkStations/TuktukShape.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYTuktukGripTest, "RocketYard.TuktukGrip", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

/** A wide level ground with the tuktuk on it, driven in its own small steps */
struct FRYTuktukGripProbe
{
	UWorld* World = nullptr;
	ATuktuk* Tuktuk = nullptr;

	FRYTuktukGripProbe()
	{
		World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYTuktukGripWorld"));
		GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
		World->InitializeActorsForPlay(FURL());
		World->BeginPlay();
		World->GetWorldSettings()->NotifyBeginPlay();
		Put(TEXT("/Engine/BasicShapes/Cube.Cube"), FVector(0.0, 0.0, -50.0), FVector(900.0, 900.0, 1.0));
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Tuktuk = World->SpawnActor<ATuktuk>(FVector(0.0, 0.0, 20.0), FRotator::ZeroRotator, Always);
	}

	~FRYTuktukGripProbe()
	{
		World->EndPlay(EEndPlayReason::Quit);
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
	}

	AStaticMeshActor* Put(const TCHAR* Mesh, const FVector& At, const FVector& Scale) const
	{
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator, Always);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Mesh));
		A->SetActorScale3D(Scale);
		A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		return A;
	}

	struct FBend
	{
		/** cm/s straight ahead, cm/s sideways at most, cm it was carried off its line, degrees of lean, s until it lay on its side (-1 = it never did) */
		float Top = 0.f, Slip = 0.f, Off = 0.f, Tip = 0.f, Fell = -1.f, Radius = 0.f;
	};

	/** Full gas on the straight, then the wheel over (1 = hard to the right) for so many seconds */
	FBend Bend(float Full, float Turn, float Seconds) const
	{
		FTuktukSim S;
		Tuktuk->Full = Full;
		FBend Out;
		for (float t = 0.f; t < 5.f; t += 0.02f)
		{
			Tuktuk->Step(S, 1.f, 0.f, false, 0.02f);
			Out.Slip = FMath::Max(Out.Slip, FMath::Abs(S.Slip) * 1000.f); // on the straight there must be none at all
		}
		Out.Top = S.Speed;
		for (float t = 0.f; t < Seconds && Out.Fell < 0.f; t += 0.02f)
		{
			Tuktuk->Step(S, 1.f, Turn, false, 0.02f);
			Out.Slip = FMath::Max(Out.Slip, FMath::Abs(S.Slip));
			Out.Off += FMath::Abs(S.Slip) * 0.02f;
			Out.Tip = FMath::Max(Out.Tip, FMath::Abs(S.Tip));
			Out.Fell = S.Stand == ETuktukStand::Down ? t : Out.Fell;
		}
		Out.Radius = static_cast<float>(TuktukShape::WheelBase) / FMath::Tan(FMath::DegreesToRadians(FMath::Max(0.1f, FMath::Abs(S.Steer))));
		return Out;
	}

	/** Full gas straight ahead from X = 0 for so many seconds: where it is then, how fast, and how high it climbed on the way */
	FVector Straight(float Seconds, float& OutSpeed, double& OutHigh) const
	{
		FTuktukSim S;
		Tuktuk->Full = 0.f;
		OutHigh = 0.0;
		for (float t = 0.f; t < Seconds; t += 0.02f)
		{
			Tuktuk->Step(S, 1.f, 0.f, false, 0.02f);
			OutHigh = FMath::Max(OutHigh, S.At.Z);
		}
		OutSpeed = S.Speed;
		return S.At;
	}
};

bool FRYTuktukGripTest::RunTest(const FString& Parameters)
{
	FRYTuktukGripProbe Yard;
	const FTuktukRow& Set = Yard.Tuktuk->Settings();
	TestTrue(TEXT("the table is filled"), Set.GripEmpty < 5000.f && Set.GripFull > Set.GripEmpty && Set.SteerFastFull >= Set.SteerFast);

	// ---- 1. The same bend with more and more on the bed
	using FBend = FRYTuktukGripProbe::FBend;
	TArray<FBend> Bends;
	for (const float Full : { 0.f, 0.25f, 0.5f, 0.75f, 1.f })
	{
		const FBend B = Yard.Bend(Full, 1.f, 1.2f);
		AddInfo(FString::Printf(TEXT("bed %3.0f%% full: %.0f cm/s, wheel hard over for 1.2 s: slides %.0f cm/s, %.0f cm off its line, leans %.1f deg, turns on %.0f cm"), Full * 100.f, B.Top, B.Slip, B.Off, B.Tip, B.Radius));
		TestTrue(TEXT("not slower than it was"), B.Top >= Set.MaxSpeed * FMath::Lerp(1.f, 0.75f, Full) - 1.f);
		if (Bends.Num() > 0)
		{
			TestTrue(TEXT("with more on the bed it slides and leans less, or as little"), B.Slip <= Bends.Last().Slip + 0.01f && B.Off <= Bends.Last().Off + 0.01f && B.Tip <= Bends.Last().Tip + 0.01f);
		}
		Bends.Add(B);
	}
	TestTrue(TEXT("empty it slides in a hard bend, but it does not swim away"), Bends[0].Slip > 50.f && Bends[0].Slip <= Set.SlideMax && Bends[0].Off < 160.f);
	TestTrue(TEXT("full it keeps its line on all wheels"), Bends.Last().Slip < 1.f && Bends.Last().Off < 1.f && Bends.Last().Tip == 0.f);
	TestTrue(TEXT("and turns in more tightly"), Bends.Last().Radius < Bends[0].Radius);

	// ---- 2. Longer: what G-90 and G-146 decided about falling over stays
	const FBend Empty = Yard.Bend(0.f, -1.f, 8.f), Laden = Yard.Bend(1.f, -1.f, 8.f), Soft = Yard.Bend(0.f, 0.5f, 8.f);
	AddInfo(FString::Printf(TEXT("held hard over: empty it falls after %.1f s, full never (%.1f deg)"), Empty.Fell, Laden.Tip));
	TestTrue(TEXT("empty it still falls, after a while"), Empty.Fell > 0.8f && Empty.Fell < 5.f);
	TestTrue(TEXT("full it never does"), Laden.Fell < 0.f && Laden.Tip == 0.f && Laden.Slip < 1.f);
	TestTrue(TEXT("a gentle bend is no matter, even empty"), Soft.Fell < 0.f && Soft.Slip < 1.f);

	// ---- 3. Which plants give way
	auto Size = [](const TCHAR* Path)
	{
		const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Path);
		return Mesh ? Mesh->GetBoundingBox().GetSize() : FVector::ZeroVector;
	};
	auto Gives = [&](const TCHAR* Path) { return TuktukRules::GivesWay(FPaths::GetBaseFilename(Path), Size(Path)); };
	for (const TCHAR* Path : { TEXT("/Game/Art/MainIsland/Nature/SM_Nature_Bush.SM_Nature_Bush"), TEXT("/Game/Art/DormIsland/SM_Dorm_ShoreBush.SM_Dorm_ShoreBush"), TEXT("/Game/Art/DormIsland/SM_Dorm_Fern.SM_Dorm_Fern"), TEXT("/Game/Art/DormIsland/SM_Dorm_CoastalBush.SM_Dorm_CoastalBush") })
	{
		TestTrue(FString::Printf(TEXT("gives way: %s"), Path), !Size(Path).IsZero() && Gives(Path));
	}
	for (const TCHAR* Path : { TEXT("/Game/Art/DormIsland/SM_DormIsland_Grass.SM_DormIsland_Grass"), TEXT("/Game/Art/MainIsland/Nature/SM_Nature_PalmA.SM_Nature_PalmA"), TEXT("/Game/Art/MainIsland/Nature/SM_Nature_TreeA.SM_Nature_TreeA"),
		TEXT("/Game/Art/DormIsland/SM_Dorm_PalmYoung.SM_Dorm_PalmYoung"), TEXT("/Game/Art/DormIsland/SM_Dorm_Rock_Boulder_A.SM_Dorm_Rock_Boulder_A"), TEXT("/Game/Art/Ships/Boat_Weed/SM_Boat_Weed.SM_Boat_Weed") })
	{
		TestTrue(FString::Printf(TEXT("does not: %s"), Path), !Size(Path).IsZero() && !Gives(Path));
	}

	// ---- 4. Through a hedge of bushes, and not through what stands behind it
	float Free = 0.f, Speed = 0.f;
	double High = 0.0;
	const FVector Open = Yard.Straight(4.f, Free, High);
	for (const double X : { 700.0, 1100.0, 1500.0 })
	{
		Yard.Put(TEXT("/Game/Art/MainIsland/Nature/SM_Nature_Bush.SM_Nature_Bush"), FVector(X, 30.0, 0.0), FVector(1.0));
	}
	const FVector Through = Yard.Straight(4.f, Speed, High);
	AddInfo(FString::Printf(TEXT("4 s of gas: %.0f cm far with nothing in the way, %.0f cm through three bushes, %.0f and %.0f cm/s, wheels %.1f cm up at most"), Open.X, Through.X, Free, Speed, High));
	TestTrue(TEXT("bushes neither stop nor slow nor lift it"), FMath::Abs(Open.X - Through.X) < 1.0 && Speed == Free && High < 2.0);
	for (const TCHAR* Solid : { TEXT("/Engine/BasicShapes/Cube.Cube"), TEXT("/Game/Art/DormIsland/SM_Dorm_Rock_Boulder_A.SM_Dorm_Rock_Boulder_A"), TEXT("/Game/Art/MainIsland/Nature/SM_Nature_PalmA.SM_Nature_PalmA") })
	{
		AStaticMeshActor* Wall = Yard.Put(Solid, FVector(1500.0, 0.0, 0.0), FVector(3.0));
		const FVector Before = Yard.Straight(4.f, Speed, High);
		TestTrue(FString::Printf(TEXT("stops it: %s (%.0f cm)"), Solid, Before.X), Before.X < 1500.0);
		Wall->Destroy();
	}
	return true;
}

#endif
