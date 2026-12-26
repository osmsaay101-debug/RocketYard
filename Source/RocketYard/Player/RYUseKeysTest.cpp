// G-94 and G-95 without starting the game: the real game mode, a prisoner and the things he uses in a world of their own.
// The key on the screen is the key that works, the other one does nothing (the server refuses it too), and a kick costs energy.
// G-111: the headlamp has one switch, whatever is in the hands. G-113: empty hands kick and throw with the left mouse button, a tool keeps it.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.UseKeys; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/DormFixture.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Escape/RocketChair.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Stamina.h"
#include "Props/SportsBall.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FarmBasketRack.h"
#include "WorkStations/Tuktuk.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYUseKeysTest, "RocketYard.UseKeys", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace UseKeysTest
{
	struct FYard
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		APC_PrisonerController* PC = nullptr;
		ACH_Prisoner* Prisoner = nullptr;
		UCOMP_PrisonerInteraction* Hands = nullptr;

		FYard()
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYUseKeysWorld"));
			World = Game->GetWorld();
			const FURL Url;
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			AStaticMeshActor* Ground = Spawn<AStaticMeshActor>(FVector(0.f, 0.f, -50.f));
			Ground->SetMobility(EComponentMobility::Movable);
			Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			Ground->SetActorScale3D(FVector(200.f, 60.f, 1.f));
			Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			World->BeginPlay();
			PC = Spawn<APC_PrisonerController>(FVector::ZeroVector);
			Prisoner = Spawn<ACH_Prisoner>(FVector(0.f, 0.f, 100.f));
			PC->Possess(Prisoner);
			Hands = Prisoner->GetInteractionComponent();
			Wait(0.5f);
		}

		~FYard()
		{
			World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought the next test down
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

		AActor* Furniture(EDormFixture Type, const FVector& At) const
		{
			const FTransform Place(At);
			ADormFixture* F = World->SpawnActorDeferred<ADormFixture>(ADormFixture::StaticClass(), Place, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			*ADormFixture::StaticClass()->FindPropertyByName(TEXT("Type"))->ContainerPtrToValuePtr<EDormFixture>(F) = Type;
			F->FinishSpawning(Place);
			return F;
		}

		void Wait(float Seconds) const
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 30.f);
			}
		}

		/** Stands in front of the thing and finds a view in which the use ray meets it; bRide: a spot where one gets on (not the tuktuk's bed) */
		bool StandAt(AActor* Thing, bool bRide = false) const
		{
			FVector Middle, Half;
			Thing->GetActorBounds(true, Middle, Half);
			const double Away[3] = { 45.0, 75.0, 110.0 };
			for (int32 Side = 0; Side < 12; ++Side)
			{
				const FVector Dir = FRotator(0.0, 90.0 * (Side % 4), 0.0).Vector();
				Prisoner->TeleportTo(FVector(Middle.X, Middle.Y, 95.0) - Dir * (FMath::Min(Half.X, 130.0) * FMath::Abs(Dir.X) + FMath::Min(Half.Y, 130.0) * FMath::Abs(Dir.Y) + Away[Side / 4]), Dir.Rotation(), false, true);
				Wait(0.2f);
				ERYUse Use;
				if (LookAt(Middle) == Thing && (!bRide || (Hands->FindUse(Use) && Use == ERYUse::Ride)))
				{
					return true;
				}
			}
			return false;
		}

		AActor* LookAt(const FVector& Point) const
		{
			const FVector Eye = Prisoner->GetPawnViewLocation();
			PC->SetControlRotation((Point - Eye).Rotation());
			Wait(0.1f);
			FHitResult Hit;
			World->LineTraceSingleByChannel(Hit, Eye, Eye + PC->GetControlRotation().Vector() * 250.0, ECC_Visibility, FCollisionQueryParams(SCENE_QUERY_STAT(UseKeysTest), false, Prisoner));
			return Hit.GetActor();
		}

		void PressE() const { Hands->HandleInteract(); Wait(0.8f); }
		void PressF() const { Hands->HandleHoldKey(); Wait(0.8f); }
	};
}

bool FRYUseKeysTest::RunTest(const FString& Parameters)
{
	using namespace UseKeysTest;

	// ---- 1. The one table
	const FKey E = EKeys::E, F = EKeys::F;
	TestEqual(TEXT("take"), RYUseKeys::KeyOf(ERYUse::Take), E);
	TestEqual(TEXT("doors, buttons, sellers"), RYUseKeys::KeyOf(ERYUse::Use), E);
	TestEqual(TEXT("ride"), RYUseKeys::KeyOf(ERYUse::Ride), F);
	TestEqual(TEXT("hold"), RYUseKeys::KeyOf(ERYUse::Hold), F);
	FString Line = RYUseKeys::Line(ERYUse::Ride, TEXT("Tuktuku Sur")).ToString();
	TestEqual(TEXT("prompt"), Line, FString(TEXT("[F] Tuktuku Sur")));
	TestEqual(TEXT("its key"), RYUseKeys::TakeKeyOff(Line), FString(TEXT("F")));
	TestEqual(TEXT("its words"), Line, FString(TEXT("Tuktuku Sur")));
	FString NoKey(TEXT("Koltuklar Dolu"));
	TestTrue(TEXT("a prompt without a key"), RYUseKeys::TakeKeyOff(NoKey).IsEmpty() && NoKey == TEXT("Koltuklar Dolu"));

	FYard Yard;
	ACH_Prisoner* P = Yard.Prisoner;

	// ---- 2. The key on the screen is the key that works
	FInventoryItemData Wood;
	Wood.ItemId = TEXT("Wood");
	Wood.DisplayName = FText::FromString(TEXT("Odun"));
	Wood.Category = EItemCategory::LegalQuota;
	Wood.QuotaValue = 1;
	Wood.Quantity = 1;
	ACaveOddity* Log = ACaveOddity::PopGoods(Yard.World, Wood, FVector(1000.0, 0.0, 30.0), FVector::ZeroVector);
	ACaveOddity* Basket = ACaveOddity::PopBasket(Yard.World, 3, FVector(2000.0, 0.0, 30.0));
	AActor* Toilet = Yard.Furniture(EDormFixture::Toilet, FVector(3000.0, 0.0, 0.0));
	AActor* Bed = Yard.Furniture(EDormFixture::Bed, FVector(4000.0, 0.0, 0.0));
	AActor* Lamp = Yard.Furniture(EDormFixture::Lamp, FVector(5000.0, 0.0, 300.0));
	AActor* Sink = Yard.Furniture(EDormFixture::Sink, FVector(6000.0, 0.0, 80.0));
	AFarmBasketRack* Rack = Yard.Spawn<AFarmBasketRack>(FVector(7000.0, 0.0, 0.0));
	ATuktuk* Tuktuk = Yard.Spawn<ATuktuk>(FVector(8000.0, 0.0, 40.0));
	ARocketChair* Chair = Yard.Spawn<ARocketChair>(FVector(9000.0, 0.0, 0.0));
	Yard.Wait(2.f);

	const struct { const TCHAR* Name; AActor* Thing; FKey Key; } Things[] = {
		{ TEXT("a log"), Log, E }, { TEXT("a basket"), Basket, F }, { TEXT("the toilet"), Toilet, F }, { TEXT("the bed"), Bed, F }, { TEXT("the lamp"), Lamp, E },
		{ TEXT("the sink"), Sink, E }, { TEXT("the basket rack"), Rack, F }, { TEXT("the tuktuk"), Tuktuk, F }, { TEXT("a rocket chair"), Chair, E } };
	for (const auto& T : Things)
	{
		if (!TestNotNull(T.Name, T.Thing) || !TestTrue(FString::Printf(TEXT("%s can be aimed at"), T.Name), Yard.StandAt(T.Thing, T.Thing == Tuktuk)))
		{
			continue;
		}
		ERYUse Use;
		TestTrue(FString::Printf(TEXT("%s can be used"), T.Name), Yard.Hands->FindUse(Use));
		TestEqual(FString::Printf(TEXT("the key of %s"), T.Name), RYUseKeys::KeyOf(Use), T.Key);
		FString Prompt = IInteractableInterface::Execute_GetInteractPrompt(T.Thing).ToString();
		AddInfo(FString::Printf(TEXT("%s: %s"), T.Name, *Prompt));
		TestEqual(FString::Printf(TEXT("the key on the screen for %s"), T.Name), RYUseKeys::TakeKeyOff(Prompt), T.Key.ToString());
	}

	// ---- 3. On and off, take and let go; the other key does nothing, also when a changed client asks for it
	auto Sits = [&] { return ADormFixture::SatOn(P) == Toilet; };
	if (Yard.StandAt(Toilet))
	{
		Yard.PressE();
		TestFalse(TEXT("E does not sit down"), Sits());
		Yard.Hands->Server_TryInteract(false);
		TestFalse(TEXT("the server refuses the wrong key"), Sits());
		Yard.PressF();
		TestTrue(TEXT("F sits down"), Sits());
		Yard.PressE();
		TestTrue(TEXT("E does not get up"), Sits());
		Yard.PressF();
		TestFalse(TEXT("F gets up"), Sits());
	}
	if (Yard.StandAt(Tuktuk, true))
	{
		Yard.PressE();
		TestNull(TEXT("E does not get on the tuktuk"), ATuktuk::RiddenBy(P));
		Yard.PressF();
		TestEqual(TEXT("F gets on the tuktuk"), ATuktuk::RiddenBy(P), Tuktuk);
		Yard.PressE();
		TestEqual(TEXT("E (the horn) leaves him on it"), ATuktuk::RiddenBy(P), Tuktuk);
		Yard.PressF();
		TestNull(TEXT("F gets off the tuktuk"), ATuktuk::RiddenBy(P));
	}
	if (Yard.StandAt(Basket))
	{
		Yard.PressE();
		TestNull(TEXT("E does not take hold of the basket"), ACaveOddity::CarriedBy(P));
		Yard.PressF();
		TestEqual(TEXT("F takes hold of the basket"), ACaveOddity::CarriedBy(P), Basket);
		Yard.PressE();
		TestEqual(TEXT("E does not let go of it"), ACaveOddity::CarriedBy(P), Basket);
		Yard.PressF();
		TestNull(TEXT("F lets go of it"), ACaveOddity::CarriedBy(P));
	}
	if (Yard.StandAt(Log))
	{
		Yard.PressF();
		TestNull(TEXT("F does not take the log"), ACaveOddity::CarriedBy(P));
		Yard.Hands->Server_TryInteract(true);
		TestNull(TEXT("the server refuses the wrong key for it"), ACaveOddity::CarriedBy(P));
		Yard.PressE();
		TestEqual(TEXT("E takes the log"), ACaveOddity::CarriedBy(P), Log);
		Yard.PressF();
		TestEqual(TEXT("F does not put it down"), ACaveOddity::CarriedBy(P), Log);
		Yard.PressE();
		TestNull(TEXT("E puts it down"), ACaveOddity::CarriedBy(P));
	}

	// ---- 4. The headlamp
	UCOMP_PrisonerTools* Tools = P->GetToolsComponent();
	for (const int32 Slot : { 0, 1, 2, 3 })
	{
		Tools->Server_EquipToolSlot(Slot);
		const bool bLit = P->IsFlashlightOn();
		Tools->Server_EquipToolSlot(4);
		TestTrue(FString::Printf(TEXT("tool %d: slot 4 touches neither the lamp nor the hands"), Slot), P->IsFlashlightOn() == bLit && P->GetEquippedToolSlot() == Slot);
		Tools->HandleToggleFlashlight();
		TestTrue(FString::Printf(TEXT("tool %d: T switches the lamp"), Slot), P->IsFlashlightOn() != bLit && P->GetEquippedToolSlot() == Slot);
		Yard.Wait(0.3f);
	}
	Tools->Server_EquipToolSlot(0);

	// ---- 5. The football
	UCOMP_Stamina* Energy = P->GetStaminaComponent();
	const float Cost = CastFieldChecked<FFloatProperty>(UCOMP_Stamina::StaticClass()->FindPropertyByName(TEXT("KickCost")))->GetPropertyValue_InContainer(Energy);
	TestTrue(TEXT("a kick has a price"), Cost > 0.f);
	const FVector Spot(-3000.0, 0.0, 95.0);
	ASportsBall* Ball = nullptr;
	auto Place = [&](ESportsBallType Type = ESportsBallType::Football)
	{
		if (Ball)
		{
			Ball->Destroy(); // it may still fly
		}
		Ball = Yard.Spawn<ASportsBall>(Spot + FVector(90.0, 0.0, -80.0));
		Ball->BallType = Type;
		P->TeleportTo(Spot, FRotator::ZeroRotator, false, true);
		Yard.PC->SetControlRotation(FRotator(5.0, 0.0, 0.0));
		Yard.Wait(0.5f);
	};
	auto Holds = [&] { return P->GetCarriedActor() == Ball; };
	Place();
	TestEqual(TEXT("the prompt at the ball"), Yard.Hands->GetBallPrompt().ToString(), FString(TEXT("[E] Topu Al   -   [Sol Tık] Şut   -   [Sağ Tık] Topu Sür")));
	Yard.PressE();
	TestTrue(TEXT("E takes the football"), Holds());
	AddInfo(FString::Printf(TEXT("with the ball: %s"), *Yard.Hands->GetBallPrompt().ToString()));
	Yard.PressE();
	TestFalse(TEXT("E puts it down"), Holds());
	Place();
	TestTrue(TEXT("the football is as big as it says"), FMath::IsNearlyEqual(Ball->GetRootComponent()->Bounds.SphereRadius, static_cast<double>(Ball->FootballRadius), 0.1));
	TestTrue(TEXT("and lies on the ground, not in it"), FMath::IsNearlyEqual(Ball->GetActorLocation().Z, static_cast<double>(Ball->FootballRadius), 2.0));
	Yard.PressE();
	Tools->HandlePrimaryUse();
	Yard.Wait(0.4f);
	Tools->HandlePrimaryUseRelease();
	Yard.Wait(0.1f);
	TestFalse(TEXT("the left mouse button throws it"), Holds());

	Energy->RefillFull();
	Place();
	const float Before = Energy->GetCurrentStamina();
	FVector From = Ball->GetActorLocation();
	Tools->HandlePrimaryUse();
	Tools->HandlePrimaryUseRelease();
	Yard.Wait(0.3f);
	AddInfo(FString::Printf(TEXT("kick: energy %.1f -> %.1f, the ball went %.0f cm"), Before, Energy->GetCurrentStamina(), FVector::Dist(From, Ball->GetActorLocation())));
	TestTrue(TEXT("the kick moves the ball"), FVector::Dist(From, Ball->GetActorLocation()) > 50.0);
	TestTrue(TEXT("the kick costs its price once"), FMath::IsNearlyEqual(Before - Energy->GetCurrentStamina(), UCOMP_Stamina::Costs(Cost), 0.01f));
	Yard.Wait(1.f);

	Place();
	Energy->DrainStamina(1000.f);
	From = Ball->GetActorLocation();
	Tools->HandlePrimaryUse();
	Tools->HandlePrimaryUseRelease();
	Yard.Wait(0.3f);
	TestTrue(TEXT("too tired: the ball stays"), FVector::Dist(From, Ball->GetActorLocation()) < 5.0);
	Yard.Hands->Server_KickBall(1.f);
	Yard.Wait(0.3f);
	TestTrue(TEXT("too tired: the server refuses it too"), FVector::Dist(From, Ball->GetActorLocation()) < 5.0);

	Energy->RefillFull();
	Place();
	Tools->Server_EquipToolSlot(1);
	From = Ball->GetActorLocation();
	TestEqual(TEXT("the prompt with a tool in the hand"), Yard.Hands->GetBallPrompt().ToString(), FString(TEXT("[E] Topu Al")));
	Tools->HandlePrimaryUse();
	Tools->HandlePrimaryUseRelease();
	Yard.Hands->Server_KickBall(1.f);
	Yard.Wait(0.5f);
	TestTrue(TEXT("a tool in the hand: no kick, the server refuses it too"), FVector::Dist(From, Ball->GetActorLocation()) < 5.0);
	Tools->Server_EquipToolSlot(0);

	Place();
	Yard.PC->SetControlRotation(FRotator(0.0, 150.0, 0.0));
	TestFalse(TEXT("behind his back it is not kicked"), Yard.Hands->GetBallPrompt().ToString().Contains(TEXT("Sol Tik")));

	Place(ESportsBallType::Basketball);
	Yard.PressE();
	TestTrue(TEXT("E takes the basketball too"), Holds());
	return true;
}

#endif
