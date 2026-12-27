// G-174: the mine cart is pushed up and down, held, braked and ridden. First the rules alone, then the real mine with prisoners who walk
// against the cart and press the real keys. A guest's machine is not in here: Tools/Tests/test_g174_vehicles.py.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.BrakeCart; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/BrakeCartRules.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyCaveLayout.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYBrakeCartTest, "RocketYard.BrakeCart", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

/** The host's mine with its cart, and prisoners who can lean on it */
struct FRYBrakeCartProbe
{
	struct FMiner
	{
		ACH_Prisoner* Who = nullptr;
		APC_PrisonerController* PC = nullptr;
		bool bPushes = false;
		/** Frames in which he stood in the middle of the cart, and the widest gap between him and it while he pushed (cm) */
		int32 Inside = 0;
		double Gap = 0.0;
		/** His last place in the cart's space, and how he got up onto the cart, if he did */
		FVector Last = FVector::ZeroVector;
		FString GotOn;
	};

	UGameInstance* Game = nullptr;
	UWorld* World = nullptr;
	ADailyCave* Cave = nullptr;
	ABrakeCart* Cart = nullptr;
	TArray<FMiner> Miners;
	float Fastest = 0.f;

	FRYBrakeCartProbe()
	{
		FMath::RandInit(174);
		Game = NewObject<UGameInstance>(GEngine);
		Game->AddToRoot();
		Game->InitializeStandalone(TEXT("RYBrakeCartWorld"));
		World = Game->GetWorld();
		const FURL Url;
		World->SetGameMode(Url);
		World->InitializeActorsForPlay(Url);
		World->BeginPlay();
		Cave = Spawn<ADailyCave>(FVector(0.0, 40000.0, 0.0));
		Run(0.3f);
		for (TActorIterator<ABrakeCart> It(World); It; ++It)
		{
			Cart = *It;
		}
		for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
		{
			It->Destroy(); // he would search them in the middle of it
		}
	}

	~FRYBrakeCartProbe()
	{
		World->EndPlay(EEndPlayReason::Quit);
		Game->Shutdown();
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
		Game->RemoveFromRoot();
	}

	template <typename T>
	T* Spawn(const FVector& At) const
	{
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		return World->SpawnActor<T>(T::StaticClass(), At, FRotator::ZeroRotator, Always);
	}

	void Join(int32 Num)
	{
		while (Miners.Num() < Num)
		{
			FMiner& New = Miners.AddDefaulted_GetRef();
			New.PC = Spawn<APC_PrisonerController>(FVector::ZeroVector);
			New.Who = Spawn<ACH_Prisoner>(Cart->GetPushPlace(true, 200.f + 120.f * Miners.Num()));
			New.PC->SetAsLocalPlayerController(); // else his body waits for the moves of another machine
			New.PC->Possess(New.Who);
		}
	}

	void Run(float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
		{
			for (const FMiner& M : Miners)
			{
				if (M.bPushes)
				{
					M.Who->AddMovementInput((Cart->GetActorLocation() - M.Who->GetActorLocation()).GetSafeNormal2D(), 1.f);
				}
			}
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 30.f);
			for (FMiner& M : Miners)
			{
				const FVector In = Cart->GetTransform().InverseTransformPosition(M.Who->GetActorLocation());
				M.Inside += !M.Who->IsSeated() && FMath::Abs(In.X) < 100.0 && FMath::Abs(In.Y) < 55.0 && In.Z < 130.0 ? 1 : 0;
				const UActorComponent* Floor = Cast<UActorComponent>(M.Who->GetMovementBaseObject());
				if (M.GotOn.IsEmpty() && !M.Who->IsSeated() && Floor && (Floor->GetOwner() == Cart || Floor->GetOwner() == Cart->Hopper))
				{
					M.GotOn = FString::Printf(TEXT("; he got up on %s, from %s to %s"), *Floor->GetName(), *M.Last.ToCompactString(), *In.ToCompactString());
				}
				M.Last = In;
				M.Gap = M.bPushes ? FMath::Max(M.Gap, FMath::Abs(In.X) - 95.0 - M.Who->GetCapsuleComponent()->GetScaledCapsuleRadius()) : M.Gap;
			}
			Fastest = Cart ? FMath::Max(Fastest, FMath::Abs(Speed())) : 0.f;
		}
	}

	/** Before the lower end he pushes uphill, behind the upper end downhill; Side = cm beside the middle */
	void Stand(int32 i, bool bUphill, float Gap, double Side = 0.0)
	{
		FMiner& M = Miners[i];
		if (M.Who->IsSeated())
		{
			Cart->GetOff(M.Who);
		}
		M.bPushes = false;
		M.Who->TeleportTo(Cart->GetPushPlace(bUphill, Gap) + Cart->GetActorRightVector() * Side, (Cart->GetActorForwardVector() * (bUphill ? -1.0 : 1.0)).Rotation(), false, true);
		M.Who->GetCharacterMovement()->StopMovementImmediately();
		M.PC->SetControlRotation((Cart->GetActorForwardVector() * (bUphill ? -1.0 : 1.0)).Rotation());
	}

	/** The place on the rails, a man's height above them; Side = cm to the right */
	FVector OnRails(float At, double Side = 0.0) const
	{
		FVector Way;
		const FVector P = Cave->GetPlan()->OnTrack(At, &Way);
		return Cave->GetActorTransform().TransformPosition(P + FVector::CrossProduct(FVector::UpVector, Way).GetSafeNormal() * Side + FVector(0.0, 0.0, 98.0));
	}

	/** Stands somewhere on the rails and does nothing */
	void Wait(int32 i, float At, double Side = 0.0)
	{
		Stand(i, true, 200.f);
		Miners[i].Who->TeleportTo(OnRails(At, Side), Miners[i].Who->GetActorRotation(), false, true);
	}

	void Begin()
	{
		Run(0.3f);
		for (FMiner& M : Miners)
		{
			M.Inside = 0;
			M.Gap = 0.0;
			M.GotOn.Reset();
		}
		Fastest = 0.f;
	}

	bool Looks(int32 i, const UPrimitiveComponent* At)
	{
		const FMiner& M = Miners[i];
		M.PC->SetControlRotation((At->Bounds.Origin - M.Who->GetPawnViewLocation()).Rotation());
		Run(0.07f);
		FVector Start, End;
		M.Who->GetInteractionTrace(Start, End);
		FHitResult Hit;
		return World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, FCollisionQueryParams(SCENE_QUERY_STAT(BrakeCartTest), false, M.Who)) && Hit.GetComponent() == At;
	}

	/** Closes the game: his controller goes, and his body with it */
	void Quit(int32 i)
	{
		Miners[i].PC->Destroy();
		if (IsValid(Miners[i].Who))
		{
			Miners[i].Who->Destroy();
		}
		Miners.RemoveAt(i);
	}

	void Press(int32 i) const { Miners[i].Who->GetInteractionComponent()->HandleInteract(); }
	void Release(int32 i) const { Miners[i].Who->GetInteractionComponent()->HandleInteractRelease(); }
	void Sit(int32 i, int32 Seat) const { Miners[i].Who->SitInSeat(Cart->Seats[Seat], Seat == 0 ? ERYSeatPose::Stand : ERYSeatPose::Boat); }

	/** Where he is in the cart's own space, and whether he stands on the floor or on the cart */
	FString Where(int32 i) const
	{
		const ACH_Prisoner* Who = Miners[i].Who;
		const UObject* Base = Who->GetMovementBaseObject();
		return FString::Printf(TEXT("he is at %s of the cart, on %s, movement mode %d%s"), *Cart->GetTransform().InverseTransformPosition(Who->GetActorLocation()).ToCompactString(),
			Base ? *Base->GetName() : TEXT("nothing"), static_cast<int32>(Who->GetCharacterMovement()->MovementMode.GetValue()), *Miners[i].GotOn);
	}

	float Along() const { return Cart->Motion.Along; }
	float Speed() const { return Cart->Motion.Speed; }
	float Bend(float At) const { return FMath::Abs(Cart->BendAt(At)); }
	const UPrimitiveComponent* Lever() const { return Cart->BrakeAim; }
	/** Runs down the track with nobody on it, as after the lever */
	void LetRun(float Speed) const
	{
		Cart->LetGo();
		Cart->bLetRun = true;
		Cart->Motion.Speed = Speed;
	}
};

bool FRYBrakeCartTest::RunTest(const FString& Parameters)
{
	using namespace BrakeCartRules;
	FRYBrakeCartProbe Mine;
	if (!TestTrue(TEXT("a mine with its cart"), Mine.Cave && Mine.Cave->GetPlan() && Mine.Cart && Mine.Cart->Hopper))
	{
		return true;
	}
	const FDailyCaveRow& Set = Mine.Cave->GetSettings();
	const float Walk = Set.CartPushSpeed * Set.FewPlayersPushFactor;

	// ---- 1. The rules alone, on every slope the mine has and steeper ones, in long and in short frames
	for (const float Dt : { 1.f / 120.f, 1.f / 30.f, 1.f / 12.f })
	{
		for (const float Pull : { -120.f, -66.f, 0.f, 66.f, 120.f })
		{
			const FString Name = FString::Printf(TEXT("frame %.3f s, hill %.0f: "), Dt, Pull);
			FStep S;
			S.Pull = Pull;
			S.Rolling = Set.CartRolling;
			for (const float Start : { 900.f, 300.f, -300.f })
			{
				S.Brake = Set.CartBrake;
				float Speed = Start, Way = 0.f, Time = 0.f;
				for (; Time < 6.f && Speed != 0.f; Time += Dt)
				{
					Speed = NextSpeed(Speed, S, Dt);
					Way += FMath::Abs(Speed) * Dt;
				}
				TestTrue(FString::Printf(TEXT("%sthe held brake stops %.0f cm/s (%.1f s, %.0f cm)"), *Name, Start, Time, Way), Speed == 0.f && Way < Start * Start / 800.f);
				for (int32 i = 0; i < 100; ++i)
				{
					Speed = NextSpeed(Speed, S, Dt);
				}
				TestEqual(Name + TEXT("and then it stands"), Speed, 0.f);
			}
			S.Brake = 0.f;
			S.bHands = true;
			for (const float Hands : { Walk, 0.f, -Walk })
			{
				S.Hands = Hands;
				float Speed = 0.f;
				for (float Time = 0.f; Time < 1.5f; Time += Dt)
				{
					Speed = NextSpeed(Speed, S, Dt);
				}
				TestTrue(FString::Printf(TEXT("%shands that want %.0f cm/s get it (%.1f)"), *Name, Hands, Speed), FMath::Abs(Speed - Hands) < 3.f);
			}
			S.Hands = Walk;
			S.bHoldBack = false;
			float Speed = Walk;
			for (float Time = 0.f; Time < 1.f; Time += Dt)
			{
				Speed = NextSpeed(Speed, S, Dt);
			}
			TestTrue(Name + TEXT("with a brakeman on it the hill may take it out of the hands"), Pull > 20.f ? Speed > Walk + 20.f : FMath::Abs(Speed - Walk) < 20.f);
		}
	}
	TestTrue(TEXT("nobody has it: it catches"), CatchesByItself(false, false, false));
	TestFalse(TEXT("somebody rides it"), CatchesByItself(true, false, false));
	TestFalse(TEXT("somebody leans on it"), CatchesByItself(false, true, false));
	TestFalse(TEXT("somebody let it run"), CatchesByItself(false, false, true));

	// G-230: the load
	TestEqual(TEXT("30% full: one has his full pace, whoever else plays"), LoadPace(0.3f, 1, 2), 1.f);
	TestEqual(TEXT("40% full: still"), LoadPace(LightLoad, 1, 1), 1.f);
	for (float Fill = 0.42f, Last = 1.f; Fill < HeavyLoad; Fill += 0.02f)
	{
		const float Pace = LoadPace(Fill, 1, 2);
		TestTrue(FString::Printf(TEXT("%.0f%% full: slower than before, but it goes (%.2f)"), Fill * 100.f, Pace), Pace < Last && Pace > 0.5f);
		Last = Pace;
	}
	for (const float Fill : { HeavyLoad, 0.9f, 1.f })
	{
		TestEqual(TEXT("75% full and more, two play, one pushes: it stays"), LoadPace(Fill, 1, 2), 0.f);
		TestTrue(TEXT("two push: it goes"), LoadPace(Fill, 2, 2) >= 0.5f);
		TestTrue(TEXT("the only player: about 30%"), FMath::IsNearlyEqual(LoadPace(Fill, 1, 1), 0.3f, 0.02f));
	}
	TestTrue(TEXT("one below it is not run over, whoever stands at the brake"), HoldsBack(true, -1, 60.f) && !HoldsBack(true, 1, 60.f) && !HoldsBack(true, 0, 60.f) && HoldsBack(false, 0, 60.f));

	// ---- 2. The real track: a steep and fairly straight piece of it, with room for ten metres either way
	float Slope = 0.f;
	float Best = -1.e9f;
	for (float A = 1300.f; A < Mine.Cave->GetPlan()->TrackLength - 1700.f; A += 50.f)
	{
		float Least = 1000.f;
		for (float B = A - 500.f; B <= A + 700.f; B += 100.f)
		{
			Least = FMath::Min(Least, Mine.Cart->GetPullAt(B) - 9000.f * Mine.Bend(B));
		}
		if (Least > Best)
		{
			Best = Least;
			Slope = A;
		}
	}
	if (!TestTrue(TEXT("the track has a slope"), Slope > 0.f && Mine.Cart->GetPullAt(Slope) > 30.f))
	{
		return true;
	}
	AddInfo(FString::Printf(TEXT("tested at %.0f of %.0f cm of the track, hill %.0f cm/s2, a push is %.0f cm/s"), Slope, Mine.Cave->GetPlan()->TrackLength, Mine.Cart->GetPullAt(Slope), Walk));
	Mine.Cart->Debug_PlaceCart(Slope, false);
	Mine.Join(1);

	// Uphill, let go, the key, downhill
	Mine.Stand(0, true, 4.f);
	Mine.Begin();
	Mine.Miners[0].bPushes = true;
	Mine.Run(3.f);
	AddInfo(FString::Printf(TEXT("up: %.0f cm in 3 s, %.0f cm/s, he was never more than %.0f cm behind"), Slope - Mine.Along(), Mine.Speed(), Mine.Miners[0].Gap));
	TestTrue(TEXT("he pushes it uphill, the brake gives way by itself"), Slope - Mine.Along() > 2.f * Walk && FMath::Abs(Mine.Speed() + Walk) < 8.f && !Mine.Cart->IsBrakeSet());
	TestTrue(TEXT("and stays at it"), Mine.Miners[0].Gap < 45.0 && Mine.Miners[0].Inside == 0);
	auto LetsGo = [&](const FString& Name)
	{
		const float From = Mine.Along();
		for (FRYBrakeCartProbe::FMiner& M : Mine.Miners)
		{
			M.bPushes = false;
		}
		Mine.Run(0.8f);
		const float Stands = Mine.Along();
		Mine.Run(4.f);
		AddInfo(FString::Printf(TEXT("%s: it stood after %.0f cm and moved %.2f cm in the 4 s after that"), *Name, FMath::Abs(Stands - From), FMath::Abs(Mine.Along() - Stands)));
		TestTrue(Name + TEXT(": nobody has it, the brake catches"), Mine.Cart->IsBrakeSet() && !Mine.Cart->IsBrakeSetByHand() && FMath::Abs(Stands - From) < 60.f);
		TestTrue(Name + TEXT(": and holds"), Mine.Along() == Stands && Mine.Speed() == 0.f);
	};
	LetsGo(TEXT("hands off uphill"));
	Mine.Miners[0].bPushes = true;
	Mine.Run(1.2f);
	TestTrue(TEXT("he pushes on"), Mine.Speed() < -0.9f * Walk);
	Mine.Press(0);
	Mine.Run(0.5f);
	const float Held = Mine.Along();
	Mine.Run(2.f);
	TestTrue(TEXT("[E] while he pushes sets the brake; it holds against him"), Mine.Cart->IsBrakeSetByHand() && Mine.Speed() == 0.f && Mine.Along() == Held);
	Mine.Press(0);
	Mine.Run(1.f);
	TestTrue(TEXT("[E] again: it goes on in his hands"), !Mine.Cart->IsBrakeSet() && Mine.Speed() < -0.9f * Walk);
	LetsGo(TEXT("after the key"));

	Mine.Cart->Debug_PlaceCart(Slope, false);
	Mine.Stand(0, false, 4.f);
	Mine.Begin();
	Mine.Miners[0].bPushes = true;
	Mine.Run(3.f);
	AddInfo(FString::Printf(TEXT("down: %.0f cm in 3 s, %.0f cm/s at most, he was never more than %.0f cm behind; "), Mine.Along() - Slope, Mine.Fastest, Mine.Miners[0].Gap) + Mine.Where(0));
	TestTrue(TEXT("downhill it goes at his pace and does not run away"), Mine.Along() - Slope > 2.f * Walk && Mine.Fastest < Walk + 8.f && Mine.Miners[0].Gap < 45.0 && Mine.Miners[0].Inside == 0);
	LetsGo(TEXT("hands off downhill"));

	// G-230: the load, for the only player there is
	auto Load = [&](float Fill) { Mine.Cart->Hopper->Stone = FMath::CeilToInt(Fill * Set.CartCapacity); };
	auto PushFor = [&](bool bUphill, float Seconds)
	{
		Mine.Cart->Debug_PlaceCart(Slope, false);
		Mine.Stand(0, bUphill, 4.f);
		Mine.Begin();
		Mine.Miners[0].bPushes = true;
		Mine.Run(Seconds);
		return Mine.Speed();
	};
	Load(0.3f);
	PushFor(true, 2.f);
	TestTrue(FString::Printf(TEXT("30%% full: it goes as if it was empty (%.0f cm/s)"), Mine.Speed()), FMath::Abs(Mine.Speed() + Walk) < 8.f);
	Load(0.6f);
	PushFor(true, 2.f);
	TestTrue(FString::Printf(TEXT("60%% full: slower (%.0f cm/s)"), Mine.Speed()), Mine.Speed() < -0.55f * Walk && Mine.Speed() > -0.9f * Walk);
	for (const float Fill : { 0.75f, 1.f })
	{
		Load(Fill);
		for (const bool bUphill : { true, false })
		{
			PushFor(bUphill, 0.f);
			Mine.Run(3.f);
			const float Goes = FMath::Abs(Mine.Speed());
			TestTrue(FString::Printf(TEXT("%.0f%% full, the only player, %s: very slow, but it goes (%.0f cm/s)"), Fill * 100.f, bUphill ? TEXT("up") : TEXT("down"), Goes),
				FMath::Abs(Goes - 0.3f * Walk) < 6.f && Mine.Cart->GetStuck() == 0 && Mine.Miners[0].Gap < 45.0);
			AddInfo(TEXT("behind a slow one: ") + Mine.Where(0));
			LetsGo(TEXT("hands off a full one"));
		}
	}

	// Two play: one alone strains in vain, the second one gets it going
	Mine.Join(2);
	for (const bool bUphill : { true, false })
	{
		for (const bool bBehind : { false, true })
		{
			const FString Name = FString::Printf(TEXT("80%% full, two play, %s, the second %s him: "), bUphill ? TEXT("up") : TEXT("down"), bBehind ? TEXT("behind") : TEXT("beside"));
			Load(0.8f);
			Mine.Wait(1, Slope - 900.f);
			PushFor(bUphill, 0.f);
			const float Start = Mine.Along();
			Mine.Run(3.f);
			TestTrue(FString::Printf(TEXT("%sone alone does not move it (%.2f cm)"), *Name, Mine.Along() - Start), FMath::Abs(Mine.Along() - Start) < 1.f && Mine.Speed() == 0.f);
			TestEqual(Name + TEXT("it strains"), Mine.Cart->GetStuck(), bUphill ? -1 : 1);
			Mine.Stand(0, bUphill, 4.f, bBehind ? 0.0 : -36.0);
			Mine.Stand(1, bUphill, bBehind ? 80.f : 4.f, bBehind ? 0.0 : 36.0);
			Mine.Miners[0].bPushes = Mine.Miners[1].bPushes = true;
			Mine.Run(0.6f);
			TestTrue(FString::Printf(TEXT("%sthe wheels turn as soon as he leans on it (%.1f cm)"), *Name, Mine.Along() - Start), (Mine.Along() - Start) * (bUphill ? -1.f : 1.f) > 5.f && Mine.Cart->GetStuck() == 0);
			Mine.Run(1.6f);
			TestTrue(FString::Printf(TEXT("%stogether it goes (%.0f cm/s)"), *Name, Mine.Speed()), Mine.Speed() * (bUphill ? -1.f : 1.f) > 0.6f * Walk);
			Mine.Miners[1].bPushes = false;
			Mine.Run(1.2f);
			const float Left = Mine.Along();
			Mine.Run(2.f);
			TestTrue(FString::Printf(TEXT("%sthe second one stops: it stands, on the hill too (%.2f cm)"), *Name, Mine.Along() - Left), Mine.Speed() == 0.f && FMath::Abs(Mine.Along() - Left) < 1.f && Mine.Cart->GetStuck() != 0);
			LetsGo(Name + TEXT("hands off"));
			TestEqual(Name + TEXT("nobody strains any more"), Mine.Cart->GetStuck(), 0);
		}
	}
	// He lets the brake go with somebody below who holds against it; then the second one closes the game in the middle of a push
	Mine.Cart->Debug_PlaceCart(Slope, false);
	Mine.Stand(0, true, 4.f);
	Mine.Sit(1, 0);
	Mine.Begin();
	Mine.Miners[0].bPushes = true;
	Mine.Run(0.8f);
	Mine.Press(1);
	Mine.Release(1);
	Mine.Run(2.f);
	TestTrue(FString::Printf(TEXT("the brakeman lets go of a full one: it does not run over the one below (%.1f cm)"), Mine.Along() - Slope), FMath::Abs(Mine.Along() - Slope) < 2.f && Mine.Miners[0].Inside == 0);
	Mine.Cart->GetOff(Mine.Miners[1].Who);
	PushFor(true, 0.f);
	Mine.Stand(0, true, 4.f, -36.0);
	Mine.Stand(1, true, 4.f, 36.0);
	Mine.Miners[0].bPushes = Mine.Miners[1].bPushes = true;
	Mine.Run(1.5f);
	Mine.Quit(1);
	Mine.Run(2.f);
	TestTrue(FString::Printf(TEXT("the second one has left the game: the other goes on slowly (%.0f cm/s)"), Mine.Speed()), FMath::Abs(Mine.Speed() + 0.3f * Walk) < 6.f);
	LetsGo(TEXT("hands off, he is alone now"));
	Mine.Cart->Hopper->Stone = 0;

	// Two: against each other, then one of them alone, then both together
	Mine.Join(2);
	Mine.Cart->Debug_PlaceCart(Slope, false);
	Mine.Stand(0, false, 4.f);
	Mine.Stand(1, true, 4.f);
	Mine.Begin();
	Mine.Miners[0].bPushes = Mine.Miners[1].bPushes = true;
	Mine.Run(1.f);
	const float Between = Mine.Along();
	Mine.Run(1.5f);
	AddInfo(TEXT("one at each end: ") + Mine.Where(0) + TEXT("; the other: ") + Mine.Where(1));
	TestTrue(TEXT("one at each end: they hold it"), FMath::Abs(Mine.Along() - Between) < 3.f && Mine.Miners[1].Inside == 0);
	Mine.Miners[1].bPushes = false;
	Mine.Run(3.f);
	AddInfo(FString::Printf(TEXT("the one in its way gave in: %.0f cm on, he was in the cart for %d frames"), Mine.Along() - Between, Mine.Miners[1].Inside));
	TestTrue(TEXT("he gives in: it goes on and shoulders him aside"), Mine.Along() - Between > 150.f && Mine.Miners[1].Inside < 3);
	LetsGo(TEXT("hands off, two people"));

	// The step at the brake
	Mine.Cart->Debug_PlaceCart(Slope, false);
	Mine.Wait(1, Slope - 900.f);
	Mine.Sit(0, 0);
	Mine.Begin();
	Mine.Run(0.5f); // right after it has caught a press does not count
	Mine.Press(0);
	Mine.Release(0);
	Mine.Run(3.f);
	TestTrue(FString::Printf(TEXT("the brakeman lets go: it rolls (%.0f cm/s)"), Mine.Speed()), Mine.Speed() > 80.f);
	Mine.Cart->Debug_PlaceCart(Slope - 400.f, false);
	Mine.LetRun(600.f);
	Mine.Press(0);
	float From = Mine.Along();
	Mine.Run(1.6f);
	Mine.Release(0);
	const float Stood = Mine.Along();
	Mine.Run(3.f);
	AddInfo(FString::Printf(TEXT("the brakeman stops 600 cm/s in %.0f cm; 3 s after he took the finger off it has moved %.2f cm"), Stood - From, Mine.Along() - Stood));
	TestTrue(TEXT("he holds the key: it stands, and it still stands when he lets go of the key"), Stood - From < 420.f && Mine.Along() == Stood && Mine.Speed() == 0.f && Mine.Cart->IsBrakeSet());
	Mine.Press(0);
	Mine.Release(0);
	Mine.Run(2.f);
	TestTrue(TEXT("the next press lets it go again"), Mine.Speed() > 40.f);
	From = Mine.Along();
	Mine.Cart->GetOff(Mine.Miners[0].Who);
	Mine.Run(1.f);
	TestTrue(TEXT("he gets off: the brake catches"), Mine.Cart->IsBrakeSet() && Mine.Speed() == 0.f && Mine.Along() - From < 40.f);

	// In the tub, nobody at the brake
	Mine.Cart->Debug_PlaceCart(Slope - 400.f, false);
	Mine.Sit(0, 1);
	Mine.Begin();
	Mine.Run(0.5f);
	Mine.Press(0);
	Mine.Release(0);
	Mine.Run(2.f);
	TestTrue(TEXT("whoever sits in the tub can let it go too"), Mine.Speed() > 40.f);
	Mine.Press(0);
	Mine.Run(1.f);
	Mine.Release(0);
	Mine.Run(1.f);
	TestTrue(TEXT("and stop it"), Mine.Speed() == 0.f && Mine.Cart->IsBrakeSet());
	Mine.Sit(1, 0);
	Mine.Run(0.7f);
	Mine.Press(0);
	Mine.Run(0.5f);
	TestTrue(TEXT("not while somebody stands at the brake"), Mine.Cart->IsBrakeSet());
	Mine.Cart->GetOff(Mine.Miners[1].Who);
	Mine.Cart->GetOff(Mine.Miners[0].Who);

	// The lever from outside
	Mine.Cart->Debug_PlaceCart(Slope - 400.f, false);
	bool bAims = false;
	for (const double X : { -78.0, -40.0, -130.0 })
	{
		for (const double Y : { 125.0, 105.0 })
		{
			if (!bAims)
			{
				Mine.Miners[0].Who->TeleportTo(Mine.Cart->GetTransform().TransformPosition(FVector(X, Y, 95.0)), FRotator::ZeroRotator, false, true);
				bAims = Mine.Looks(0, Mine.Lever());
			}
		}
	}
	if (TestTrue(TEXT("he can look at the lever"), bAims))
	{
		Mine.Press(0);
		Mine.Run(1.5f);
		TestTrue(TEXT("the lever lets it run, with nobody on it"), !Mine.Cart->IsBrakeSet() && Mine.Speed() > 30.f);
		Mine.Cart->Debug_PlaceCart(Slope - 400.f, false);
		Mine.Looks(0, Mine.Lever());
		Mine.LetRun(500.f);
		From = Mine.Along();
		Mine.Press(0);
		Mine.Run(1.5f);
		TestTrue(FString::Printf(TEXT("the lever stops a fast one (%.0f cm)"), Mine.Along() - From), Mine.Cart->IsBrakeSetByHand() && Mine.Speed() == 0.f && Mine.Along() - From < 200.f);
	}

	// Somebody in its way: slow and fast, where there is room, and where the rock stands close on one side
	struct FPlace { const TCHAR* Name; float At; double Side; };
	TArray<FPlace> Places = { { TEXT("in the open"), Slope, 0.0 } };
	const FCollisionQueryParams NoCart(SCENE_QUERY_STAT(BrakeCartTest), false, Mine.Cart);
	for (float A = 1500.f; Places.Num() < 2 && A < Mine.Cave->GetPlan()->TrackLength - 900.f; A += 40.f)
	{
		for (const double Side : { -1.0, 1.0 })
		{
			if (Places.Num() < 2 && Mine.World->OverlapBlockingTestByChannel(Mine.OnRails(A, Side * 92.0) + FVector(0.0, 0.0, 14.0), FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeCapsule(31.f, 74.f), NoCart))
			{
				Places.Add({ TEXT("close to the rock"), A, Side * 15.0 });
			}
		}
	}
	for (const FPlace& Place : Places)
	{
		for (const float Fast : { 130.f, 260.f, 500.f, 850.f })
		{
			Mine.Cart->Debug_PlaceCart(Place.At - 430.f, false);
			Mine.Wait(1, Place.At - 1000.f);
			Mine.Wait(0, Place.At, Place.Side);
			Mine.Begin();
			Mine.LetRun(Fast);
			for (int32 i = 0; i < 270 && Mine.Along() < Place.At + 260.f; ++i)
			{
				Mine.Run(0.03f);
			}
			AddInfo(FString::Printf(TEXT("%s, %.0f cm/s: the cart came %.0f cm far, he was in it for %d frames"), Place.Name, Fast, Mine.Along() - Place.At + 430.f, Mine.Miners[0].Inside));
			TestTrue(TEXT("it does not run through him"), Mine.Miners[0].Inside < 3 && Mine.Along() > Place.At);
		}
	}

	// The end of the rails
	Mine.Cart->Debug_PlaceCart(Mine.Cave->GetPlan()->TrackLength - 330.f, false);
	Mine.Wait(1, Slope);
	Mine.Stand(0, false, 4.f);
	Mine.Begin();
	Mine.Miners[0].bPushes = true;
	Mine.Run(3.f);
	AddInfo(TEXT("at the end of the rails: ") + Mine.Where(0));
	TestTrue(TEXT("at the end of the rails it stands"), Mine.Speed() == 0.f && FMath::Abs(Mine.Along() - (Mine.Cave->GetPlan()->TrackLength - 260.f)) < 1.f && Mine.Miners[0].Inside == 0);
	Mine.Stand(0, true, 4.f);
	Mine.Begin();
	Mine.Miners[0].bPushes = true;
	Mine.Run(2.f);
	TestTrue(TEXT("and from there he pushes it back"), Mine.Speed() < -0.9f * Walk);
	LetsGo(TEXT("hands off at the end"));

	// The morning: down with the elevator, the cart with its brake set in front of him
	Mine.Cart->ResetForDay();
	Mine.Run(0.2f);
	const FTransform Cage = Mine.Cave->GetCage()->GetComponentTransform();
	TInlineComponentArray<UStaticMeshComponent*> All(Mine.Cave);
	bool bPulled = false;
	for (const double Y : { -110.0, 110.0, -90.0, 90.0 })
	{
		for (const double X : { -120.0, 0.0, 120.0 })
		{
			for (const UStaticMeshComponent* C : All)
			{
				if (bPulled || !C->GetStaticMesh() || C->GetAttachParent() != Mine.Cave->GetCage() || !C->GetStaticMesh()->GetName().Contains(TEXT("Lever")))
				{
					continue;
				}
				Mine.Miners[0].Who->TeleportTo(Cage.TransformPosition(FVector(X, Y, 100.0)), FRotator::ZeroRotator, false, true);
				if (Mine.Looks(0, C))
				{
					Mine.Press(0);
					Mine.Run(0.3f);
					bPulled = Mine.Cave->IsLiftMoving();
				}
			}
		}
	}
	if (TestTrue(TEXT("he pulls the lever in the elevator"), bPulled))
	{
		Mine.Run(6.f);
		TestTrue(TEXT("they are down"), Mine.Cave->IsLiftDown() && Mine.Cart->IsInCage() && Mine.Cart->IsBrakeSet());
		Mine.Stand(0, false, 3.f);
		Mine.Begin();
		Mine.Miners[0].bPushes = true;
		Mine.Run(4.5f);
		AddInfo(FString::Printf(TEXT("the morning: %.0f cm out of the elevator in 4.5 s"), Mine.Along()));
		TestTrue(TEXT("a push is enough to get it out of the elevator"), Mine.Along() > 330.f && Mine.Miners[0].Inside == 0);
		LetsGo(TEXT("hands off in the hall"));
		// And back into it
		Mine.Stand(0, true, 4.f);
		Mine.Begin();
		Mine.Miners[0].bPushes = true;
		Mine.Run(6.f);
		TestTrue(TEXT("he pushes it back in, the buffer holds it"), Mine.Along() == 0.f && Mine.Cart->IsBrakeSet());
	}
	return true;
}

#endif
