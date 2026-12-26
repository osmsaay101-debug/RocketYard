// G-174: why Space sometimes did nothing, and the choice about a find.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Jump; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYEconomy.h"
#include "Core/ServerSessions.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYPrisonerMovementComponent.h"
#include "UI/WBP_FindChoice.h"
#include "UI/WBP_MainHUDBase.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYJumpBreathTest, "RocketYard.Jump.Breath", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYJumpWedgedTest, "RocketYard.Jump.Wedged", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYFindChoiceTest, "RocketYard.FindChoice", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace JumpTest
{
	struct FYard
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		APC_PrisonerController* PC = nullptr;
		ACH_Prisoner* Prisoner = nullptr;
		URYPrisonerMovementComponent* Move = nullptr;

		FYard()
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYJumpWorld"));
			World = Game->GetWorld();
			const FURL Url;
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			Block(FVector(0.0, 0.0, -50.0), FRotator::ZeroRotator, FVector(400.0, 60.0, 1.0));
			World->BeginPlay();
			PC = Spawn<APC_PrisonerController>(FVector::ZeroVector);
			Prisoner = Spawn<ACH_Prisoner>(FVector(-15000.0, 0.0, 100.0));
			PC->SetAsLocalPlayerController(); // else nobody moves his body
			PC->Possess(Prisoner);
			Move = CastChecked<URYPrisonerMovementComponent>(Prisoner->GetCharacterMovement());
			Wait(0.5f);
		}

		~FYard()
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

		void Block(const FVector& At, const FRotator& Turn, const FVector& Metres) const
		{
			AStaticMeshActor* Box = Spawn<AStaticMeshActor>(At);
			Box->SetMobility(EComponentMobility::Movable);
			Box->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			Box->SetActorRotation(Turn);
			Box->SetActorScale3D(Metres);
			Box->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		}

		void Frame() const
		{
			++GFrameCounter;
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}

		void Wait(float Seconds) const
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
			{
				Frame();
			}
		}

		/** Presses and lets go of Space; true = he goes up */
		bool Space() const
		{
			const double From = Prisoner->GetActorLocation().Z;
			Prisoner->Jump();
			Frame();
			Prisoner->StopJumping();
			Wait(0.2f);
			return Prisoner->GetActorLocation().Z > From + 30.0;
		}
	};
}

bool FRYJumpBreathTest::RunTest(const FString& Parameters)
{
	JumpTest::FYard Yard;
	UCOMP_Stamina* Energy = Yard.Prisoner->GetStaminaComponent();
	TestEqual(TEXT("everything costs a quarter less (DT_Economy)"), FRYEconomyRow::Get().EnergyUse, 0.75f, 0.001f);
	TestTrue(TEXT("rested he jumps"), Yard.Space());
	Yard.Wait(1.5f);

	// [Shift] and W held for 20 s
	Energy->RefillFull();
	Energy->SetWantsToSprint(true);
	Yard.Prisoner->SetMoveSpeed(true);
	int32 Frames = 0, OutOfBreath = 0, NoJump = 0;
	bool bJumpedOutOfBreath = false;
	for (; Frames < 600; ++Frames)
	{
		Yard.Prisoner->AddMovementInput(FVector::ForwardVector, 1.f);
		Yard.Frame();
		OutOfBreath += Energy->IsExhausted() ? 1 : 0;
		NoJump += Energy->CanJump() ? 0 : 1;
	}
	AddInfo(FString::Printf(TEXT("running for 20 s: out of breath in %.0f %% of the time (until now no jump in all of it), no jump now in %.0f %%"), 100.f * OutOfBreath / Frames, 100.f * NoJump / Frames));
	TestTrue(TEXT("he was out of breath"), OutOfBreath > 0);
	TestEqual(TEXT("Space works all the time while he only runs"), NoJump, 0);
	for (int32 i = 0; i < 300 && !Energy->IsExhausted(); ++i)
	{
		Yard.Prisoner->AddMovementInput(FVector::ForwardVector, 1.f);
		Yard.Frame();
	}
	const bool bLatched = Energy->IsExhausted();
	bJumpedOutOfBreath = Yard.Space();
	TestTrue(TEXT("out of breath from running he still jumps"), bLatched && bJumpedOutOfBreath);
	Energy->SetWantsToSprint(false);
	Yard.Wait(1.f);

	Energy->DrainStamina(1000.f);
	TestFalse(TEXT("with no energy at all he does not"), Yard.Space());
	Yard.Wait(1.3f);
	TestTrue(TEXT("and soon he does again"), Yard.Space());
	Yard.Wait(1.5f);

	Energy->RefillFull();
	const float Full = Energy->GetCurrentStamina();
	Energy->TryConsumeJump();
	TestEqual(TEXT("a jump costs three quarters of its price"), Full - Energy->GetCurrentStamina(), Energy->JumpCost * 0.75f, 0.01f);

	// what a guest's machine is left with after a correction: on the floor, with the count of a jump in the air
	Yard.Wait(1.f);
	Yard.Prisoner->JumpCurrentCount = 1;
	Yard.Frame();
	TestEqual(TEXT("on the floor no jump is counted"), Yard.Prisoner->JumpCurrentCount, 0);
	TestTrue(TEXT("and he jumps"), Yard.Space());
	return true;
}

bool FRYJumpWedgedTest::RunTest(const FString& Parameters)
{
	JumpTest::FYard Yard;
	UCOMP_Stamina* Energy = Yard.Prisoner->GetStaminaComponent();
	struct FCase { const TCHAR* Name; double X; };
	// In none of these IsHeldUp() was needed (2026-12-26): the engine finds a floor in time. They show that he gets out, not that it is the cause
	const FCase Cases[] = { { TEXT("between two crates"), 0.0 }, { TEXT("in a groove"), 2000.0 }, { TEXT("in a funnel"), 4000.0 } };
	// two crates 50 cm apart: his capsule (34 cm) rests on both edges
	Yard.Block(FVector(-125.0, 0.0, 100.0), FRotator::ZeroRotator, FVector(2.0, 4.0, 2.0));
	Yard.Block(FVector(125.0, 0.0, 100.0), FRotator::ZeroRotator, FVector(2.0, 4.0, 2.0));
	// two slabs leaning at 60 degrees against each other
	Yard.Block(FVector(2000.0 - 90.0, 0.0, 150.0), FRotator(-60.0, 0.0, 0.0), FVector(4.0, 4.0, 0.4));
	Yard.Block(FVector(2000.0 + 90.0, 0.0, 150.0), FRotator(60.0, 0.0, 0.0), FVector(4.0, 4.0, 0.4));
	// four of them
	for (int32 Side = 0; Side < 4; ++Side)
	{
		const FRotator Turn(0.0, 90.0 * Side, 0.0);
		Yard.Block(FVector(4000.0, 0.0, 150.0) - Turn.Vector() * 90.0, FRotator(-60.0, 90.0 * Side, 0.0), FVector(4.0, 4.0, 0.4));
	}
	for (const FCase& C : Cases)
	{
		Energy->RefillFull();
		Yard.Prisoner->TeleportTo(FVector(C.X, 0.0, 420.0), FRotator::ZeroRotator, false, true);
		Yard.Wait(2.5f);
		int32 Falling = 0;
		for (int32 i = 0; i < 30; ++i)
		{
			Yard.Frame();
			Falling += Yard.Move->IsFalling() ? 1 : 0;
		}
		AddInfo(FString::Printf(TEXT("%s: at %.0f cm, 'falling' in %d of 30 frames, held up: %s"), C.Name, Yard.Prisoner->GetActorLocation().Z, Falling, Yard.Move->IsHeldUp() ? TEXT("yes") : TEXT("no")));
		TestTrue(FString::Printf(TEXT("%s: he hangs above the ground"), C.Name), Yard.Prisoner->GetActorLocation().Z > 110.0);
		for (int32 i = 1; i <= 3; ++i)
		{
			Energy->RefillFull();
			TestTrue(FString::Printf(TEXT("%s: Space works, press %d"), C.Name, i), Yard.Space());
			Yard.Wait(2.f);
		}
	}
	// in the open one press in the air is still nothing
	Yard.Prisoner->TeleportTo(FVector(-10000.0, 0.0, 100.0), FRotator::ZeroRotator, false, true);
	Yard.Wait(1.f);
	Energy->RefillFull();
	Yard.Space();
	double Highest = 0.0;
	const double OneJump = 100.0 + FMath::Square(Yard.Move->JumpZVelocity) / (2.0 * -Yard.Move->GetGravityZ()) + 15.0;
	for (int32 i = 0; i < 30; ++i)
	{
		Yard.Prisoner->Jump();
		Yard.Frame();
		Yard.Prisoner->StopJumping();
		Highest = FMath::Max(Highest, Yard.Prisoner->GetActorLocation().Z);
		if (Yard.Move->IsMovingOnGround())
		{
			break;
		}
	}
	TestTrue(TEXT("no second jump in the air"), Highest < OneJump);
	return true;
}

bool FRYFindChoiceTest::RunTest(const FString& Parameters)
{
	FInventoryItemData Watch;
	Watch.ItemId = FName(TEXT("GoldWatch"));
	Watch.Category = EItemCategory::Contraband;
	Watch.QuotaValue = 1;
	Watch.Quantity = 1;

	// the strip
	FRYFindOffers Strip;
	int32 Id = 0;
	bool bHandIn = false;
	TestFalse(TEXT("nothing on offer: the wheel is free"), Strip.Scroll(1));
	Strip.Add(7, Watch, 10.0);
	Strip.Add(8, Watch, 10.0);
	TestFalse(TEXT("the [E] of a moment ago is no answer"), Strip.Confirm(10.1, Id, bHandIn));
	TestTrue(TEXT("the wheel is taken"), Strip.Scroll(-1) && Strip.bHandIn);
	Strip.Scroll(1);
	TestFalse(TEXT("back to the bag"), Strip.bHandIn);
	Strip.Scroll(-1);
	TestTrue(TEXT("the answer"), Strip.Confirm(11.0, Id, bHandIn) && Id == 7 && bHandIn);
	TestFalse(TEXT("once"), Strip.Confirm(11.1, Id, bHandIn));
	Strip.Remove(7, 11.2);
	TestFalse(TEXT("the next one is asked anew"), Strip.bHandIn || Strip.Confirm(11.3, Id, bHandIn));
	TestTrue(TEXT("and answered"), Strip.Confirm(12.0, Id, bHandIn) && Id == 8 && !bHandIn);

	// the server
	JumpTest::FYard Yard;
	UCOMP_PrisonerStash* Stash = Yard.Prisoner->GetStashComponent();
	const auto Offer = [&]() { const int32 Next = RocketYardSessions::AllocateSessionId() + 1; Yard.PC->OfferContrabandChoice(Watch, nullptr); return Next; };
	const FVector Here = Yard.Prisoner->GetActorLocation();
	int32 Now = Offer();
	Yard.Wait(0.5f);
	TestEqual(TEXT("until he answers nothing is in the bag"), Stash->SecretStash.Num(), 0);
	Yard.PC->Server_SubmitContrabandChoice(Now + 5, false);
	Yard.Wait(0.3f);
	TestEqual(TEXT("an offer that was never made gives nothing"), Stash->SecretStash.Num(), 0);
	Yard.Prisoner->TeleportTo(Here + FVector(3000.0, 0.0, 0.0), FRotator::ZeroRotator, false, true);
	Yard.PC->Server_SubmitContrabandChoice(Now, false);
	Yard.Wait(0.3f);
	TestEqual(TEXT("not from far away"), Stash->SecretStash.Num(), 0);
	Yard.Prisoner->TeleportTo(Here, FRotator::ZeroRotator, false, true);
	Yard.PC->Server_SubmitContrabandChoice(Now, false);
	Yard.Wait(0.3f);
	TestEqual(TEXT("kept: it is in the bag"), Stash->SecretStash.Num(), 1);
	Yard.PC->Server_SubmitContrabandChoice(Now, false);
	Yard.Wait(0.3f);
	const auto Count = [Stash]() { int32 N = 0; for (const FInventoryItemData& It : Stash->SecretStash) { N += FMath::Max(1, It.Quantity); } return N; };
	TestEqual(TEXT("not twice"), Count(), 1);
	Now = Offer();
	Stash->SuspicionLevel = 50.f;
	Yard.PC->Server_SubmitContrabandChoice(Now, true);
	Yard.Wait(0.3f);
	TestTrue(TEXT("handed in: not in the bag, less suspicion"), Count() == 1 && Stash->SuspicionLevel < 49.f);
	Now = Offer();
	Yard.Wait(31.f);
	Yard.PC->Server_SubmitContrabandChoice(Now, false);
	TestEqual(TEXT("no answer: it went to the guard"), Count(), 1);

	// the tool squares
	TestEqual(TEXT("the squares are away"), UWBP_MainHUDBase::ToolDockAlpha(0.f, false, false), 0.f);
	TestEqual(TEXT("there with the bag"), UWBP_MainHUDBase::ToolDockAlpha(0.f, true, false), 1.f);
	TestEqual(TEXT("there for a moment"), UWBP_MainHUDBase::ToolDockAlpha(2.f, false, false), 1.f);
	TestEqual(TEXT("never at a game table"), UWBP_MainHUDBase::ToolDockAlpha(2.f, true, true), 0.f);
	return true;
}

#endif
