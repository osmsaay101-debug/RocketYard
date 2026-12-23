#include "Core/RYTestLibrary.h"
#include "Player/ItemPickupActor.h"
#include "ProfilingDebugging/MiscTrace.h"
#include "RenderTimer.h"
#include "AudioDevice.h"
#include "AudioThread.h"
#include "DynamicRHI.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "TimerManager.h"
#include "Misc/OutputDeviceNull.h"
#include "Blueprint/UserWidget.h"
#include "Core/PC_PrisonerController.h"
#include "GameFramework/GameStateBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Stamina.h"
#include "Player/COMP_PrisonerTools.h"
#include "InputCoreTypes.h"
#include "WorkStations/CaughtSeaActor.h"

void URYTestLibrary::PressKeyOn(UUserWidget* Target, FName KeyName)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Target ? Target->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, 0.f, [WeakTarget = TWeakObjectPtr<UUserWidget>(Target), KeyName]()
	{
		if (UUserWidget* Widget = WeakTarget.Get())
		{
			const TSharedRef<SWidget> Slate = Widget->TakeWidget();
			const FKeyEvent Event(FKey(KeyName), FModifierKeysState(), 0, false, 0, 0);
			Slate->OnKeyDown(Slate->GetTickSpaceGeometry(), Event);
			Slate->OnKeyUp(Slate->GetTickSpaceGeometry(), Event);
		}
	});
#endif
}

void URYTestLibrary::RunLater(UWorld* World, float DelaySeconds, TFunction<void()>&& Fn)
{
#if !UE_BUILD_SHIPPING
	const FTimerDelegate Call = FTimerDelegate::CreateLambda(MoveTemp(Fn));
	if (DelaySeconds <= 0.f)
	{
		World->GetTimerManager().SetTimerForNextTick(Call);
	}
	else
	{
		FTimerHandle Handle;
		World->GetTimerManager().SetTimer(Handle, Call, DelaySeconds, false);
	}
#endif
}

void URYTestLibrary::CallLater(UObject* Target, const FString& Command, float DelaySeconds)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Target ? Target->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, DelaySeconds, [WeakTarget = TWeakObjectPtr<UObject>(Target), Command]()
	{
		if (UObject* Obj = WeakTarget.Get())
		{
			FOutputDeviceNull Ar;
			if (!Obj->CallFunctionByNameWithArguments(*Command, Ar, nullptr, true))
			{
				UE_LOG(LogTemp, Warning, TEXT("RYTest CallLater failed: %s on %s"), *Command, *Obj->GetName());
			}
		}
	});
#endif
}

AActor* URYTestLibrary::SpawnActorForTest(UObject* WorldContext, TSubclassOf<AActor> Class, FVector Location, FRotator Rotation)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World || !Class)
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World->SpawnActor<AActor>(Class, Location, Rotation, Params);
#else
	return nullptr;
#endif
}

void URYTestLibrary::MoveLater(AActor* Target, FVector Location, float DelaySeconds)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Target ? Target->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, DelaySeconds, [WeakTarget = TWeakObjectPtr<AActor>(Target), Location]()
	{
		if (AActor* Actor = WeakTarget.Get())
		{
			Actor->SetActorLocation(Location, false, nullptr, ETeleportType::TeleportPhysics);
		}
	});
#endif
}

void URYTestLibrary::SendMiniGameInputLater(APC_PrisonerController* Player, APrisonMiniGameActor* Source, int32 Value)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Player ? Player->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, 0.f, [WeakPlayer = TWeakObjectPtr<APC_PrisonerController>(Player), WeakSource = TWeakObjectPtr<APrisonMiniGameActor>(Source), Value]()
	{
		if (APC_PrisonerController* P = WeakPlayer.Get())
		{
			P->Server_MiniGameInput(WeakSource.Get(), Value);
		}
	});
#endif
}

void URYTestLibrary::OfferContrabandLater(APC_PrisonerController* Player, const FInventoryItemData& Item)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Player ? Player->GetWorld() : nullptr;
	if (!World || !Player->HasAuthority())
	{
		return;
	}
	RunLater(World, 0.f, [WeakPlayer = TWeakObjectPtr<APC_PrisonerController>(Player), Item]()
	{
		if (APC_PrisonerController* P = WeakPlayer.Get())
		{
			P->OfferContrabandFind(Item, nullptr);
		}
	});
#endif
}

void URYTestLibrary::RebuildWidgetWithLateGameState(UUserWidget* Widget, float HideSeconds)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Widget ? Widget->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, 0.f, [WeakWidget = TWeakObjectPtr<UUserWidget>(Widget), HideSeconds]()
	{
		UUserWidget* W = WeakWidget.Get();
		UWorld* Wld = W ? W->GetWorld() : nullptr;
		if (!Wld)
		{
			return;
		}
		TWeakObjectPtr<AGameStateBase> Saved = Wld->GetGameState();
		Wld->SetGameState(nullptr);
		W->RemoveFromParent();
		W->AddToViewport(0);
		RunLater(Wld, HideSeconds, [WeakWorld = TWeakObjectPtr<UWorld>(Wld), Saved]()
		{
			if (UWorld* Back = WeakWorld.Get())
			{
				if (!Back->GetGameState() && Saved.IsValid())
				{
					Back->SetGameState(Saved.Get());
				}
			}
		});
	});
#endif
}

void URYTestLibrary::PressPrimaryUseLater(ACH_Prisoner* Prisoner, bool bPressed)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	if (!World || !Prisoner->IsLocallyControlled())
	{
		return;
	}
	RunLater(World, 0.f, [WeakPrisoner = TWeakObjectPtr<ACH_Prisoner>(Prisoner), bPressed]()
	{
		ACH_Prisoner* P = WeakPrisoner.Get();
		UCOMP_PrisonerTools* Tools = P ? P->GetToolsComponent() : nullptr;
		if (Tools)
		{
			if (bPressed)
			{
				Tools->HandlePrimaryUse();
			}
			else
			{
				Tools->HandlePrimaryUseRelease();
			}
		}
	});
#endif
}

void URYTestLibrary::ExhaustStaminaLater(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	if (!World || !Prisoner->HasAuthority())
	{
		return;
	}
	RunLater(World, 0.f, [WeakPrisoner = TWeakObjectPtr<ACH_Prisoner>(Prisoner)]()
	{
		if (ACH_Prisoner* P = WeakPrisoner.Get())
		{
			if (UCOMP_Stamina* Stamina = P->GetStaminaComponent())
			{
				for (int32 i = 0; i < 100 && Stamina->TryConsumeJump(); ++i)
				{
				}
			}
		}
	});
#endif
}

void URYTestLibrary::PressSecondaryUseLater(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	if (!World || !Prisoner->IsLocallyControlled())
	{
		return;
	}
	RunLater(World, 0.f, [WeakPrisoner = TWeakObjectPtr<ACH_Prisoner>(Prisoner)]()
	{
		ACH_Prisoner* P = WeakPrisoner.Get();
		if (UCOMP_PrisonerTools* Tools = P ? P->GetToolsComponent() : nullptr)
		{
			Tools->HandleSecondaryUse();
		}
	});
#endif
}

AActor* URYTestLibrary::SpawnLiveFishForTest(ACH_Prisoner* Caster, FVector Location)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Caster ? Caster->GetWorld() : nullptr;
	if (!World || !Caster->HasAuthority())
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ACaughtSeaActor* Fish = World->SpawnActor<ACaughtSeaActor>(ACaughtSeaActor::StaticClass(), Location, FRotator::ZeroRotator, Params);
	if (Fish)
	{
		// lands where it starts; the sea is far off so it does not flop away during the test
		Fish->InitCatch(ESeaCatchType::Mackerel, Location, Location, Location + FVector(20000.f, 0.f, 0.f), Location.Z - 500.f, Caster);
	}
	return Fish;
#else
	return nullptr;
#endif
}

FVector4 URYTestLibrary::GetUnitTimesMs()
{
	const auto Ms = [](uint32 Cycles) { return static_cast<double>(FPlatformTime::ToMilliseconds(Cycles)); };
	return FVector4(Ms(GGameThreadTime), Ms(GRenderThreadTime), Ms(GRHIThreadTime), Ms(RHIGetGPUFrameCycles(0)));
}

float URYTestLibrary::GetGameVolume(UObject* WorldContext)
{
	float Volume = -1.f;
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (FAudioDeviceHandle Device = World ? World->GetAudioDevice() : FAudioDeviceHandle())
	{
		FAudioDevice* Audio = Device.GetAudioDevice();
		FAudioThread::RunCommandOnAudioThread([Audio, &Volume]() { Volume = Audio->GetTransientPrimaryVolume(); });
		FAudioCommandFence Fence;
		Fence.BeginFence();
		Fence.Wait();
	}
	return Volume;
}

void URYTestLibrary::TraceRegion(const FString& Name, bool bBegin)
{
#if !UE_BUILD_SHIPPING
	if (bBegin)
	{
		TRACE_BEGIN_REGION(*Name);
	}
	else
	{
		TRACE_END_REGION(*Name);
	}
#endif
}

AActor* URYTestLibrary::DropItemForTest(UObject* WorldContext, const FInventoryItemData& Item, FVector Location)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World || World->GetNetMode() == NM_Client)
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	AItemPickupActor* Pickup = World->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), Location, FRotator::ZeroRotator, Params);
	if (Pickup)
	{
		Pickup->InitDroppedItem(Item, false, FVector(0.f, 0.f, 50.f));
	}
	return Pickup;
#else
	return nullptr;
#endif
}
