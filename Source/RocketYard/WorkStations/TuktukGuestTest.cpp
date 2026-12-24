// G-110: a guest at the wheel of the tuktuk: two worlds in one process, the host's and his, each with its own uneven frames; what they send
// each other arrives late, unevenly and not always. Measured: how much his view shakes, and how far his tuktuk is from the host's.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.TuktukGuest; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Player/CH_Prisoner.h"
#include "WorkStations/Tuktuk.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYTuktukGuestTest, "RocketYard.TuktukGuest", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

/** One machine with the tuktuk and its driver on it */
struct FRYTuktukGuestProbe
{
	UWorld* World = nullptr;
	ATuktuk* Tuktuk = nullptr;
	ACH_Prisoner* Driver = nullptr;
	double Time = 0.0;

	explicit FRYTuktukGuestProbe(const TCHAR* Name, bool bGuest)
	{
		World = UWorld::CreateWorld(EWorldType::Game, false, Name);
		GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
		World->InitializeActorsForPlay(FURL());
		World->BeginPlay();
		World->GetWorldSettings()->NotifyBeginPlay();
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>(FVector(0.0, 0.0, -50.0), FRotator::ZeroRotator, Always);
		Ground->SetMobility(EComponentMobility::Movable);
		Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		Ground->SetActorScale3D(FVector(900.0, 900.0, 1.0));
		Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		Tuktuk = World->SpawnActor<ATuktuk>(FVector(0.0, 0.0, 20.0), FRotator::ZeroRotator, Always);
		Driver = World->SpawnActor<ACH_Prisoner>(FVector(0.0, 400.0, 120.0), FRotator::ZeroRotator, Always);
		if (bGuest)
		{
			World->SpawnActor<APC_PrisonerController>(FVector::ZeroVector, FRotator::ZeroRotator, Always)->Possess(Driver);
		}
		else
		{
			Driver->SetAutonomousProxy(true);
		}
		Driver->SitInSeat(Tuktuk->Seats[0], ERYSeatPose::Drive);
		if (bGuest)
		{
			Tuktuk->SetRole(ROLE_SimulatedProxy);
		}
	}

	~FRYTuktukGuestProbe()
	{
		World->EndPlay(EEndPlayReason::Quit);
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
	}

	void Frame(float Dt)
	{
		++GFrameCounter;
		World->Tick(LEVELTICK_All, Dt);
		Time += Dt;
	}

	const FTuktukSim& Now() const { return Tuktuk->Now_; }
	const FTuktukMotion& Motion() const { return Tuktuk->Motion; }
	uint8 LastWish() const { return Tuktuk->WishId; }
	void Press(const FVector2D& Keys) const { Tuktuk->AddLocalWish(Keys); }
	void Hear(uint8 Id, const FVector2D& Keys) const { Tuktuk->ServerWish(Driver, Id, static_cast<float>(Keys.Y), static_cast<float>(Keys.X)); }
	void Receive(const FTuktukMotion& New, bool bInJumps) const
	{
		Tuktuk->Motion = New;
		Tuktuk->OnRep_Motion();
		if (bInJumps)
		{
			// As it was before G-110: a part of it at once
			Tuktuk->ShiftBy(Tuktuk->OwedAt * 0.15, Tuktuk->OwedYaw * 0.15f, Tuktuk->OwedSpeed * 0.15f);
			Tuktuk->OwedAt = FVector::ZeroVector;
			Tuktuk->OwedYaw = Tuktuk->OwedSpeed = 0.f;
		}
	}
	/** How far his tuktuk was from the host's, at the same point of the drive (cm); negative = cannot be said */
	double Mistake(const FTuktukMotion& Host) const
	{
		if (Tuktuk->SentAt[Host.WishId] <= 0.0 || Tuktuk->Past.Num() < 2)
		{
			return -1.0;
		}
		const double When = Tuktuk->SentAt[Host.WishId] + Host.SinceWish;
		int32 i = Tuktuk->Past.Num() - 1;
		while (i > 0 && Tuktuk->Past[i - 1].Time > When)
		{
			--i;
		}
		const ATuktuk::FPast& B = Tuktuk->Past[i];
		const ATuktuk::FPast& A = Tuktuk->Past[FMath::Max(0, i - 1)];
		const double T = B.Time > A.Time ? FMath::Clamp((When - A.Time) / (B.Time - A.Time), 0.0, 1.0) : 1.0;
		return FVector::Dist2D(FMath::Lerp(A.At, B.At, T), Host.At);
	}
};

bool FRYTuktukGuestTest::RunTest(const FString& Parameters)
{
	struct FLine { const TCHAR* Name; double Ping; double Uneven; double Lost; };
	for (const bool bInJumps : { true, false })
	for (const FLine& Line : { FLine{ TEXT("40 ms"), 0.04, 0.003, 0.0 }, FLine{ TEXT("80 ms, uneven, 1 of 100 lost"), 0.08, 0.010, 0.01 }, FLine{ TEXT("150 ms, uneven, 2 of 100 lost"), 0.15, 0.020, 0.02 } })
	{
		FRYTuktukGuestProbe Host(TEXT("RYTuktukHostWorld"), false);
		FRYTuktukGuestProbe Guest(TEXT("RYTuktukGuestWorld"), true);
		FRandomStream Luck(7);
		auto Late = [&] { return Line.Ping * 0.5 - Line.Uneven * FMath::Loge(1.0 - Luck.FRand() * 0.999); };
		struct FUp { double At; uint8 Id; FVector2D Keys; };
		struct FDown { double At; FTuktukMotion Motion; };
		TArray<FUp> Up;
		TArray<FDown> Down;
		double NextSend = 0.0;
		uint8 Told = Guest.LastWish();
		FVector Was = FVector::ZeroVector, WasMoving = FVector::ZeroVector;
		float WasYaw = 0.f, WasTurning = 0.f;
		int32 Seen = 0;
		TArray<double> Shake, YawShake, Wrong;
		double Way = 0.0;
		while (Guest.Time < 60.0)
		{
			const float HostDt = Luck.FRandRange(1.f / 75.f, 1.f / 45.f), GuestDt = Luck.FRandRange(1.f / 80.f, 1.f / 50.f);
			if (Host.Time + HostDt <= Guest.Time + GuestDt)
			{
				for (int32 i = 0; i < Up.Num(); ++i)
				{
					if (Up[i].At <= Host.Time + HostDt)
					{
						Host.Hear(Up[i].Id, Up[i].Keys);
						Up.RemoveAt(i--);
					}
				}
				Host.Frame(HostDt);
				if (Host.Time >= NextSend)
				{
					NextSend = Host.Time + 1.0 / 30.0;
					if (Luck.FRand() >= Line.Lost)
					{
						Down.Add({ Host.Time + Late(), Host.Motion() });
					}
				}
				continue;
			}
			// Gas for six seconds, now and then to the right and to the left, let it roll, back up a little
			const double Beat = FMath::Fmod(Guest.Time, 9.0);
			const FVector2D Keys(Beat > 1.5 && Beat < 2.7 ? 0.3 : Beat > 3.5 && Beat < 5.2 ? -0.3 : 0.0, Beat < 6.0 ? 1.0 : Beat < 7.8 ? 0.0 : -1.0);
			Guest.Press(Keys);
			for (int32 i = 0; i < Down.Num(); ++i)
			{
				if (Down[i].At <= Guest.Time + GuestDt)
				{
					if (const double By = Guest.Mistake(Down[i].Motion); By >= 0.0 && Guest.Time > 3.0)
					{
						Wrong.Add(By);
					}
					Guest.Receive(Down[i].Motion, bInJumps);
					Down.RemoveAt(i--);
				}
			}
			Guest.Frame(GuestDt);
			if (Guest.LastWish() != Told)
			{
				Told = Guest.LastWish();
				if (Luck.FRand() >= Line.Lost)
				{
					Up.Add({ Guest.Time + Late(), Told, Keys });
				}
			}
			// The view shakes where a frame does not go on as the one before it
			const FVector Moving = (Guest.Now().At - Was) / GuestDt;
			const float Yaw = static_cast<float>(Guest.Now().Rot.Rotator().Yaw);
			const float Turning = FRotator::NormalizeAxis(Yaw - WasYaw) / GuestDt;
			if (++Seen > 180)
			{
				Shake.Add((Moving - WasMoving).Size2D() * GuestDt);
				YawShake.Add(FMath::Abs(FRotator::NormalizeAxis(Turning - WasTurning)) * GuestDt);
				Way += FVector::Dist2D(Guest.Now().At, Was);
			}
			Was = Guest.Now().At;
			WasYaw = Yaw;
			WasMoving = Moving;
			WasTurning = Turning;
		}
		Shake.Sort();
		YawShake.Sort();
		Wrong.Sort();
		if (!TestTrue(TEXT("There is something to measure"), Shake.Num() > 100 && Wrong.Num() > 100))
		{
			return false;
		}
		auto Mean = [](const TArray<double>& All) { double Sum = 0.0; for (const double One : All) { Sum += One; } return Sum / All.Num(); };
		auto Of = [](const TArray<double>& All, double Part) { return All[FMath::Min(All.Num() - 1, static_cast<int32>(All.Num() * Part))]; };
		AddInfo(FString::Printf(TEXT("%s, %s: %.0f m driven; shake of a frame %.2f cm in the mean, %.2f cm in the worst of 20, %.2f cm in the worst of 100; turn %.3f / %.3f deg; from the host's place %.1f cm in the middle, %.1f cm in the worst of 20, %.1f cm at most"),
			bInJumps ? TEXT("in jumps") : TEXT("now"), Line.Name, Way / 100.0, Mean(Shake), Of(Shake, 0.95), Of(Shake, 0.99), Mean(YawShake), Of(YawShake, 0.99), Of(Wrong, 0.5), Of(Wrong, 0.95), Wrong.Last()));
		TestTrue(TEXT("It was driving, on its wheels"), Way > 20000.0 && Guest.Now().Stand == ETuktukStand::Wheels && Host.Now().Stand == ETuktukStand::Wheels);
		if (!bInJumps)
		{
			TestTrue(TEXT("He drives where the host sees him"), Of(Wrong, 0.95) < 60.0);
			TestTrue(TEXT("It does not shake"), Mean(Shake) < 0.5);
		}
	}
	return true;
}

#endif
