// G-102: 40 of every kind and mixed loads on the bed of the tuktuk: nothing hangs in the air, what lay on a piece that is taken comes
// down at once, a load comes back from the save as it was, one of the smaller bed too. What lies where is written to
// Saved/TuktukBed/*.json, from the real components, to be measured and drawn from outside.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.TuktukBed; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_PersistTypes.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Player/CH_Prisoner.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/TuktukShape.h"
#include "WorkStations/TuktukStow.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYTuktukBedTest, "RocketYard.TuktukBed", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace TuktukBedTest
{
	FInventoryItemData Item(const TCHAR* Id, int32 Quantity = 1)
	{
		FInventoryItemData One;
		One.ItemId = FName(Id);
		One.DisplayName = FText::FromString(Id);
		if (One.ItemId == FName(TEXT("Mackerel")))
		{
			One.ItemId = FName(TEXT("Fish"));
			One.DisplayName = FText::FromString(TEXT("Uskumru"));
		}
		One.QuotaValue = 1;
		One.Quantity = Quantity;
		return One;
	}

	struct FYard
	{
		UWorld* World = nullptr;
		ATuktuk* Tuktuk = nullptr;
		AStaticMeshActor* Ground = nullptr;

		FYard()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYTuktukBedTestWorld"));
			GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
			const FURL Url;
			World->InitializeActorsForPlay(Url);
			World->BeginPlay();
			World->GetWorldSettings()->NotifyBeginPlay(); // there is no game mode to do it
			Ground = Spawn<AStaticMeshActor>(FVector(0.0, 0.0, -50.0));
			Ground->SetMobility(EComponentMobility::Movable);
			Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			Ground->SetActorScale3D(FVector(200.0, 200.0, 1.0));
			Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			Tuktuk = Spawn<ATuktuk>(FVector(0.0, 0.0, 20.0));
			// The models come later in a game; here they are needed at once
			for (const TPair<FName, uint8*>& Row : LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_CaveOddities.DT_CaveOddities"))->GetRowMap())
			{
				reinterpret_cast<const FCaveOddityRow*>(Row.Value)->Mesh.LoadSynchronous();
			}
			Wait(0.5f);
		}

		~FYard()
		{
			World->EndPlay(EEndPlayReason::Quit);
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
		}

		template <typename T>
		T* Spawn(const FVector& At) const
		{
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			return World->SpawnActor<T>(T::StaticClass(), At, FRotator::ZeroRotator, Always);
		}

		void Wait(float Seconds) const
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 60.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 60.f);
			}
		}

		void Clear() const
		{
			TArray<ACaveOddity*> All;
			for (TActorIterator<ACaveOddity> It(World); It; ++It)
			{
				All.Add(*It);
			}
			for (ACaveOddity* One : All)
			{
				One->Destroy();
			}
			Wait(0.05f);
		}

		/** One more of this on the bed; false = no room (it is gone again) */
		bool Load(const TCHAR* Kind, const FVector* Aim = nullptr) const
		{
			const FVector Over = Tuktuk->GetActorTransform().TransformPosition(FVector(-160.0, 0.0, 260.0));
			ACaveOddity* Piece = FCString::Strcmp(Kind, TEXT("Basket")) == 0 ? ACaveOddity::PopBasket(World, 20, Over)
				: ACaveOddity::PopGoods(World, FCString::Strcmp(Kind, TEXT("Crate")) == 0 ? Item(TEXT("Crop"), 12) : Item(Kind), Over, FVector::ZeroVector);
			if (Piece && Tuktuk->HasRoom() && Tuktuk->Stow(Piece, Aim))
			{
				return true;
			}
			if (Piece)
			{
				Piece->Destroy();
			}
			return false;
		}

		TArray<ACaveOddity*> On() const
		{
			TArray<ACaveOddity*> Out;
			ACaveOddity::GoodsOn(Tuktuk, Out);
			return Out;
		}

		/** Every piece let down once more where it lies: how far it hangs above that (cm), and how many do not lie well */
		float Hanging(int32& OutBad, float& OutHigh) const
		{
			struct FOne { TuktukStow::FThing Thing; TuktukStow::FPut Put; };
			TArray<FOne> All;
			OutBad = 0;
			OutHigh = 0.f;
			for (const ACaveOddity* Piece : On())
			{
				FOne One;
				One.Thing = TuktukStow::ThingOf(Piece);
				if (Piece->GetRootComponent()->GetAttachParent() != Tuktuk->GetBed() || !TuktukStow::FromBed(One.Thing, Piece->GetRootComponent()->GetRelativeTransform(), One.Put))
				{
					++OutBad;
					continue;
				}
				All.Add(One);
			}
			All.StableSort([](const FOne& A, const FOne& B) { return A.Put.Z < B.Put.Z; });
			TuktukStow::FLoad Load;
			float Worst = 0.f;
			for (const FOne& One : All)
			{
				TuktukStow::FPut Down = One.Put;
				OutBad += Load.Drop(One.Thing, Down) == TuktukStow::EHold::None ? 1 : 0;
				Worst = FMath::Max(Worst, One.Put.Z - Down.Z);
				OutHigh = FMath::Max(OutHigh, One.Put.Z + One.Thing.Way[One.Put.bTurned]->Tall);
				Load.Add(One.Thing, One.Put);
			}
			return Worst;
		}

		/** What is seen on the bed, from the bed */
		void Write(const TCHAR* Name) const
		{
			FlushAsyncLoading();
			Wait(0.4f); // the models have come and slid to their places
			const FTransform Bed = Tuktuk->GetBed()->GetComponentTransform();
			FString Out(TEXT("["));
			int32 Number = 0;
			for (const ACaveOddity* Piece : On())
			{
				auto Add = [&](const UStaticMesh* Mesh, const FTransform& World)
				{
					const FTransform T = World.GetRelativeTransform(Bed);
					const FVector L = T.GetLocation(), S = T.GetScale3D();
					const FQuat Q = T.GetRotation();
					Out += FString::Printf(TEXT("%s\n{\"n\":%d,\"row\":\"%s\",\"mesh\":\"%s\",\"at\":[%.3f,%.3f,%.3f],\"q\":[%.6f,%.6f,%.6f,%.6f],\"s\":[%.5f,%.5f,%.5f]}"), Out.Len() > 1 ? TEXT(",") : TEXT(""), Number,
						*Piece->GetRow().ToString(), *Mesh->GetPathName(), L.X, L.Y, L.Z, Q.X, Q.Y, Q.Z, Q.W, S.X, S.Y, S.Z);
				};
				TArray<UStaticMeshComponent*> Parts;
				Piece->GetComponents(Parts);
				for (const UStaticMeshComponent* Part : Parts)
				{
					if (const UInstancedStaticMeshComponent* Many = Cast<UInstancedStaticMeshComponent>(Part))
					{
						for (int32 i = 0; i < Many->GetInstanceCount(); ++i)
						{
							FTransform One;
							Many->GetInstanceTransform(i, One, true);
							Add(Many->GetStaticMesh(), One);
						}
					}
					else if (Part->GetStaticMesh() && Part->IsVisible())
					{
						Add(Part->GetStaticMesh(), Part->GetComponentTransform());
					}
				}
				++Number;
			}
			FFileHelper::SaveStringToFile(Out + TEXT("\n]\n"), *(FPaths::ProjectSavedDir() / TEXT("TuktukBed") / Name + TEXT(".json")));
		}
	};
}

bool FRYTuktukBedTest::RunTest(const FString& Parameters)
{
	using namespace TuktukBedTest;
	FYard Yard;
	if (!TestTrue(TEXT("a tuktuk on its wheels"), Yard.Tuktuk && Yard.Tuktuk->IsOnWheels()))
	{
		return false;
	}
	int32 Bad = 0;
	float High = 0.f;
	auto Good = [&](const FString& What)
	{
		const float Hang = Yard.Hanging(Bad, High);
		AddInfo(FString::Printf(TEXT("%s: %d pieces, %.0f cm high, hangs %.2f cm at most, %d lie badly"), *What, Yard.On().Num(), High, Hang, Bad));
		TestTrue(What + TEXT(": nothing hangs in the air"), Hang < 0.6f && Bad == 0);
		TestTrue(What + TEXT(": not higher than it may be"), High <= TuktukStow::Most + 0.1f);
	};

	// 40 of one kind
	for (const TCHAR* Kind : { TEXT("Wood"), TEXT("Hay"), TEXT("Fish"), TEXT("Mackerel"), TEXT("FishMeat"), TEXT("Tallow"), TEXT("YellowBoot"), TEXT("Stone"), TEXT("Iron"), TEXT("MetalSupport"), TEXT("Crate"), TEXT("Basket") })
	{
		Yard.Clear();
		for (int32 i = 0; i < 40 && Yard.Load(Kind); ++i)
		{
		}
		Good(Kind);
		Yard.Write(Kind);
	}

	// Mixed
	const TCHAR* Kinds[] = { TEXT("Wood"), TEXT("Wood"), TEXT("Wood"), TEXT("Hay"), TEXT("Fish"), TEXT("Stone"), TEXT("Crate"), TEXT("Basket"), TEXT("IronOre"), TEXT("Mackerel") };
	int32 Refused = 0;
	double Slowest = 0.0, SumMs = 0.0;
	int32 Asked = 0;
	for (int32 Round = 0; Round < 8; ++Round)
	{
		Yard.Clear();
		FRandomStream Rand(40 + Round);
		for (int32 i = 0; i < 40; ++i)
		{
			Refused += Yard.Load(Kinds[Rand.RandHelper(UE_ARRAY_COUNT(Kinds))]) ? 0 : 1;
		}
		Good(FString::Printf(TEXT("mixed %d"), Round));
		if (Round < 2)
		{
			Yard.Write(Round == 0 ? TEXT("Mixed0") : TEXT("Mixed1"));
		}
		// The dearest question: one more on a full bed
		for (const TCHAR* Kind : { TEXT("Wood"), TEXT("Hay"), TEXT("Stone"), TEXT("Fish") })
		{
			ACaveOddity* Piece = ACaveOddity::PopGoods(Yard.World, Item(Kind), FVector(0.0, 900.0, 60.0), FVector::ZeroVector);
			FTransform At;
			const FVector Aim = Yard.Tuktuk->GetActorTransform().TransformPosition(FVector(-160.0, 20.0, 110.0));
			for (const FVector* Where : { static_cast<const FVector*>(nullptr), &Aim })
			{
				Yard.Tuktuk->FindRoom(Piece, Where, At); // its shape is made once
				const double From = FPlatformTime::Seconds();
				for (int32 i = 0; i < 20; ++i)
				{
					Yard.Tuktuk->FindRoom(Piece, Where, At);
				}
				const double Ms = (FPlatformTime::Seconds() - From) * 50.0;
				Slowest = FMath::Max(Slowest, Ms);
				SumMs += Ms;
				++Asked;
			}
			Piece->Destroy();
		}
	}
	AddInfo(FString::Printf(TEXT("mixed: %d of 320 found no room; FindRoom on a full bed %.3f ms on average, %.3f ms at worst"), Refused, SumMs / Asked, Slowest));
	TestTrue(TEXT("FindRoom under a millisecond"), Slowest < 1.0);

	// One after the other is taken from below, on a slope and turned
	Yard.Ground->SetActorRotation(FRotator(9.f, 0.f, 6.f));
	Yard.Tuktuk->DebugPut(FVector(0.0, 0.0, 20.0), 35.f);
	Yard.Wait(1.f);
	TestTrue(TEXT("it stands on the slope"), Yard.Tuktuk->GetActorUpVector().Z < 0.995);
	AddInfo(TEXT("on the slope: ") + Yard.Tuktuk->GetActorRotation().ToCompactString());
	for (const TCHAR* Load : { TEXT("Wood"), TEXT("Mixed") })
	{
		Yard.Clear();
		FRandomStream Rand(7);
		for (int32 i = 0; i < 40; ++i)
		{
			Yard.Load(FCString::Strcmp(Load, TEXT("Mixed")) == 0 ? Kinds[Rand.RandHelper(UE_ARRAY_COUNT(Kinds))] : Load);
		}
		float WorstAfter = 0.f, HighAfter = 0.f;
		double SlowestStow = 0.0;
		TArray<double> Frames;
		int32 BadAfter = 0, Taken = 0;
		for (; Yard.On().Num() > 3; ++Taken)
		{
			TArray<ACaveOddity*> Now = Yard.On();
			Now.Sort([&](const ACaveOddity& A, const ACaveOddity& B) { return A.GetRootComponent()->GetRelativeLocation().Z < B.GetRootComponent()->GetRelativeLocation().Z; });
			Now[Rand.RandHelper(FMath::Min(6, Now.Num()))]->Destroy();
			if (Taken == 6)
			{
				Yard.Write(*(FString(Load) + TEXT("Taken")));
			}
			const double Begin = FPlatformTime::Seconds();
			Yard.Tuktuk->Restack();
			SlowestStow = FMath::Max(SlowestStow, (FPlatformTime::Seconds() - Begin) * 1000.0);
			const double From = FPlatformTime::Seconds();
			Yard.Wait(0.05f); // three frames
			Frames.Add((FPlatformTime::Seconds() - From) * 1000.0);
			WorstAfter = FMath::Max(WorstAfter, Yard.Hanging(Bad, High));
			BadAfter += Bad;
			HighAfter = FMath::Max(HighAfter, High);
		}
		const double SlowestFrames = FMath::Max(Frames);
		const int32 SlowestAt = Frames.Find(SlowestFrames);
		Frames.Sort();
		AddInfo(FString::Printf(TEXT("%s: three frames after a taking: %.1f ms in the middle, %.1f ms the second slowest, %.1f ms the slowest (taking %d)"), Load, Frames[Frames.Num() / 2], Frames.Last(1), SlowestFrames, SlowestAt));
		AddInfo(FString::Printf(TEXT("%s: %d taken from below one by one; 0.05 s later the rest hangs %.2f cm at most, %d lie badly, never higher than %.0f cm; the new stowing took %.2f ms at worst"), Load, Taken, WorstAfter, BadAfter, HighAfter, SlowestStow));
		TestTrue(TEXT("what lay on it has come down"), WorstAfter < 0.6f && BadAfter == 0);
		TestTrue(TEXT("and nothing has climbed"), HighAfter <= TuktukStow::Most + 0.1f);
	}
	Yard.Ground->SetActorRotation(FRotator::ZeroRotator);
	Yard.Tuktuk->DebugPut(FVector(0.0, 0.0, 20.0), 0.f);
	Yard.Wait(1.f);

	// Aimed into the bed: near there; and thrown onto it: tidy in the end
	Yard.Clear();
	for (const FVector2D& Aim : { FVector2D(-240.0, 50.0), FVector2D(-240.0, -40.0), FVector2D(-90.0, 0.0), FVector2D(-165.0, 0.0) })
	{
		const FVector Point = Yard.Tuktuk->GetActorTransform().TransformPosition(FVector(Aim, TuktukShape::BedFloor));
		TestTrue(TEXT("inside the boards"), Yard.Tuktuk->IsInside(Point));
		TestTrue(TEXT("there is room"), Yard.Load(TEXT("Stone"), &Point));
		const FVector Lies = Yard.On().Last()->GetRootComponent()->GetRelativeLocation();
		AddInfo(FString::Printf(TEXT("aimed at %s: lies at %s"), *Aim.ToString(), *Lies.ToCompactString()));
		TestTrue(TEXT("near where he aims"), FVector2D::Distance(FVector2D(Lies), Aim) < 60.0);
	}
	for (int32 i = 0; i < 6; ++i)
	{
		const FVector Over = Yard.Tuktuk->GetActorTransform().TransformPosition(FVector(-100.0 - 25.0 * i, 30.0 - 12.0 * i, 190.0));
		ACaveOddity::PopGoods(Yard.World, Item(i % 2 ? TEXT("Wood") : TEXT("Fish")), Over, FVector::ZeroVector);
	}
	ACaveOddity::Pop(Yard.World, TEXT("Bowling"), Yard.Tuktuk->GetActorTransform().TransformPosition(FVector(-200.0, 0.0, 170.0)), FVector::ZeroVector);
	ACaveOddity::Pop(Yard.World, TEXT("Drum"), Yard.Tuktuk->GetActorTransform().TransformPosition(FVector(20.0, 0.0, 260.0)), FVector::ZeroVector); // onto the roof
	Yard.Wait(14.f);
	Good(TEXT("thrown onto it"));
	Yard.Write(TEXT("Thrown"));

	// Through the save and back
	Yard.Clear();
	FRandomStream Rand(99);
	for (int32 i = 0; i < 40; ++i)
	{
		Yard.Load(Kinds[Rand.RandHelper(UE_ARRAY_COUNT(Kinds))]);
	}
	auto Places = [&]()
	{
		TArray<FString> Out;
		for (const ACaveOddity* Piece : Yard.On())
		{
			Out.Add(Piece->GetRow().ToString() + Piece->GetRootComponent()->GetRelativeLocation().ToCompactString());
		}
		Out.Sort();
		return Out;
	};
	const TArray<FString> Before = Places();
	TArray<FRYSavedGoods> Save;
	ACaveOddity::SaveGoods(Yard.World, Save);
	Yard.Clear();
	ACaveOddity::LoadGoods(Yard.World, Save);
	TestTrue(TEXT("the saved load lies as it was left"), Places() == Before && Before.Num() > 20);
	Good(TEXT("loaded again"));

	// A save of the smaller bed: its floor was at 66, its front at -26, the pieces in the rows of the old FindRoom, five layers of them
	Yard.Clear();
	Save.Reset();
	for (int32 i = 0; i < 40; ++i)
	{
		FRYSavedGoods One;
		One.Item = i % 3 == 0 ? Item(TEXT("Fish")) : i % 3 == 1 ? Item(TEXT("Wood")) : Item(TEXT("Crop"), 12);
		One.At = FTransform(FRotator(0.f, i % 2 ? 90.f : 7.f, 0.f), FVector(-50.0 - 31.0 * (i % 4), i % 2 ? 33.0 : -33.0, 81.0 + 31.0 * (i / 8)));
		One.bOnTuktuk = true;
		Save.Add(One);
	}
	ACaveOddity::LoadGoods(Yard.World, Save);
	Good(TEXT("from an old save"));
	Yard.Write(TEXT("OldSave"));
	int32 Pieces = 0;
	for (TActorIterator<ACaveOddity> It(Yard.World); It; ++It)
	{
		++Pieces;
	}
	TestEqual(TEXT("nothing of it is lost"), Pieces, 40);
	AddInfo(FString::Printf(TEXT("%d of them stand beside it"), Pieces - Yard.On().Num()));

	// By hand: at the boards and into the bed
	Yard.Clear();
	APC_PrisonerController* PC = Yard.Spawn<APC_PrisonerController>(FVector::ZeroVector);
	ACH_Prisoner* Who = Yard.Spawn<ACH_Prisoner>(Yard.Tuktuk->GetActorTransform().TransformPosition(FVector(-165.0, -190.0, 100.0)));
	PC->Possess(Who);
	Yard.Wait(0.6f);
	for (const double Height : { 100.0, TuktukShape::BedFloor })
	{
		ACaveOddity::GiveGoods(Who, Item(TEXT("Wood")), true);
		ACaveOddity* Log = ACaveOddity::CarriedBy(Who);
		FVector Eye, End;
		Who->GetInteractionTrace(Eye, End);
		const FVector Point = Yard.Tuktuk->GetActorTransform().TransformPosition(FVector(-165.0, Height > 90.0 ? -TuktukShape::BedSide - 4.0 : -10.0, Height));
		PC->SetControlRotation((Point - Eye).Rotation());
		Yard.Wait(0.4f);
		if (TestNotNull(TEXT("a log in his hands"), Log))
		{
			ACaveOddity::HandleInteract(Who);
			AddInfo(FString::Printf(TEXT("[E] at height %.0f: the log lies at %s"), Height, *Log->GetRootComponent()->GetRelativeLocation().ToCompactString()));
			TestTrue(TEXT("[E] puts it on the bed"), Log->GetRootComponent()->GetAttachParent() == Yard.Tuktuk->GetBed() && !ACaveOddity::CarriedBy(Who));
			Yard.Wait(0.4f);
		}
	}
	Good(TEXT("by hand"));
	return true;
}

#endif
