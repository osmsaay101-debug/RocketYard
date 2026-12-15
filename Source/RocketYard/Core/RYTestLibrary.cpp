#include "Core/RYTestLibrary.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "TimerManager.h"
#include "Misc/OutputDeviceNull.h"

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
