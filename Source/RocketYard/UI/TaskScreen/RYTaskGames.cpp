// Rocket Yard - G-22: the task screen games by number.
#include "UI/TaskScreen/RYTaskGame.h"

std::unique_ptr<FRYTaskLogic> RYMakeTaskLogic(ERYTask Game)
{
	switch (Game)
	{
	case ERYTask::LockPick: return RYMakeLockPickLogic();
	case ERYTask::Dice: return RYMakeDiceLogic();
	case ERYTask::Rocket: return RYMakeRocketLogic();
	default: return nullptr;
	}
}

std::unique_ptr<FRYTaskView> RYMakeTaskView(ERYTask Game, FRYTaskLogic& InLogic)
{
	switch (Game)
	{
	case ERYTask::LockPick: return RYMakeLockPickView(InLogic);
	case ERYTask::Dice: return RYMakeDiceView(InLogic);
	case ERYTask::Rocket: return RYMakeRocketView(InLogic);
	default: return nullptr;
	}
}
